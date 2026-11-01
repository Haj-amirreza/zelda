#!/usr/bin/env python3
"""Read-only continuation report/check; checkpoint.py refreshes saved summaries."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = "docs/continuation/tasks.json"
SNAPSHOT = "docs/continuation/snapshot.json"
CURRENT = "docs/continuation/CURRENT_FA.md"
FORMAT = "ootfa-continuation-v1"
STATUSES = {"planned", "ready", "in_progress", "partial", "blocked", "completed"}
GENERATED = {SNAPSHOT, CURRENT, "PROJECT_STATE.json"}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_registry(root: Path, registry: dict, state: dict | None = None) -> list[str]:
    errors = []
    if not isinstance(registry, dict):
        return ["Task registry must be an object"]
    if registry.get("format") != FORMAT:
        errors.append("Unknown continuation registry format")
    tasks = registry.get("tasks", [])
    if not isinstance(tasks, list) or not tasks:
        return errors + ["Task registry must contain a nonempty list"]
    if any(not isinstance(task, dict) for task in tasks):
        return errors + ["Each task must be an object"]
    ids = [task.get("id") for task in tasks]
    if any(not isinstance(task_id, str) for task_id in ids) or len(set(ids)) != len(ids):
        return errors + ["Task IDs must be unique strings"]
    gates = registry.get("gates", {})
    if not isinstance(gates, dict):
        return errors + ["Gate registry must be an object"]
    known = set(ids) | set(gates)
    for task in tasks:
        task_id = task["id"]
        for field in ("title", "runbook", "last_detail", "next_action", "reviewed_at_utc"):
            if not isinstance(task.get(field), str) or not task[field].strip():
                errors.append(f"{task_id}: missing {field}")
        for field in ("depends_on", "read_first", "inputs", "outputs", "validation", "evidence"):
            if not isinstance(task.get(field), list) or any(not isinstance(x, str) for x in task[field]):
                errors.append(f"{task_id}: invalid {field}")
        if errors:
            # Do not interpret malformed field values as paths/dependencies.
            continue
        if task.get("status") not in STATUSES:
            errors.append(f"{task_id}: unknown status")
        for dependency in task.get("depends_on", []):
            if dependency not in known or dependency == task_id:
                errors.append(f"{task_id}: invalid dependency {dependency}")
        for relative in [task.get("runbook", ""), *task.get("read_first", [])]:
            path = root / relative
            if not relative or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
                errors.append(f"{task_id}: missing/outside instruction {relative}")
    if errors:
        return errors
    by_id = {task["id"]: task for task in tasks}
    active = registry.get("active_task")
    if active not in by_id:
        errors.append("Active task does not exist")
    elif by_id[active].get("status") == "completed":
        errors.append("Active task is already completed")
    # A dependency cycle would make a future step impossible to resume.
    visiting, visited = set(), set()

    def visit(task_id):
        if task_id in visiting:
            errors.append(f"Dependency cycle at {task_id}")
            return
        if task_id in visited:
            return
        visiting.add(task_id)
        for dependency in by_id[task_id].get("depends_on", []):
            if dependency in by_id:
                visit(dependency)
        visiting.remove(task_id)
        visited.add(task_id)

    for task_id in by_id:
        visit(task_id)
    if state is not None:
        if not isinstance(state, dict):
            return errors + ["Project state must be an object"]
        if state.get("execution_plan", {}).get("next_task") != active:
            errors.append("PROJECT_STATE next_task differs from registry active_task; refresh checkpoint")
        if active in by_id and state.get("next_step") != by_id[active].get("next_action"):
            errors.append("PROJECT_STATE next_step differs from the active task action; refresh checkpoint")
    return errors


def source_hashes(root: Path) -> dict[str, str]:
    paths = set()
    suffixes = {".py", ".c", ".h", ".inc", ".json", ".md", ".toml", ".lock", ".ttf", ".bps", ".txt"}
    for directory in ("src", "native", "scripts", "tests", "translations", "review", "docs", "assets", "patches"):
        base = root / directory
        if base.is_dir():
            paths.update(path for path in base.rglob("*")
                         if path.is_file() and not path.is_symlink() and path.suffix in suffixes
                         and "__pycache__" not in path.parts)
    for name in ("AGENTS.md", "README.md", "pyproject.toml", "uv.lock", ".gitignore", "LICENSE"):
        if (root / name).is_file():
            paths.add(root / name)
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(paths) if str(path.relative_to(root)) not in GENERATED}


def atomic_write(path: Path, data: str) -> None:
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def state_digest(state: dict) -> str:
    canonical = json.dumps(state, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sync_resume(root: Path, state: dict) -> None:
    """Called only from the real checkpoint path; does not mark tasks passed."""
    registry = read_json(root / REGISTRY)
    if not isinstance(state, dict):
        raise ValueError("Project state must be an object")
    errors = validate_registry(root, registry)
    if errors:
        raise ValueError("Invalid continuation registry: " + "; ".join(errors))
    active = next(task for task in registry["tasks"] if task["id"] == registry["active_task"])
    state["next_step"] = active["next_action"]
    state.setdefault("execution_plan", {})["next_task"] = active["id"]
    state["continuation"] = {"registry": REGISTRY, "current": CURRENT, "snapshot": SNAPSHOT,
                             "guide": "docs/continuation/README_FA.md", "active_task": active["id"],
                             "updated_at_utc": state["updated_at_utc"]}
    snapshot = {"format": FORMAT, "updated_at_utc": state["updated_at_utc"],
                "active_task": active["id"], "inputs_sha256": source_hashes(root),
                "state_sha256": state_digest(state)}
    coverage = state.get("translation_coverage", {})
    markdown = ["# نقطهٔ ادامهٔ خودکار", "", "این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.", "",
                f"زمان checkpoint: `{state['updated_at_utc']}`", "",
                f"تسک بعدی: **{active['id']} — {active['title']}**؛ وضعیت: `{active['status']}`", "",
                f"دستورکار: [{Path(active['runbook']).name}]({Path(active['runbook']).name})", "",
                "## آخرین جزئیات", "", active["last_detail"], "", "## اقدام بعدی", "", active["next_action"], "",
                "## وضعیت متن", "",
                f"draft: {coverage.get('draft', 'unknown')}؛ completed: {coverage.get('completed', 'unknown')}؛ missing: {coverage.get('missing', 'unknown')}", "",
                "## کنترل شروع", "", "```bash", "cd /workspace/zelda", "python3 scripts/resume.py --check",
                f"python3 scripts/resume.py --task {active['id']}", "```", "",
                "## مراجع", "", "- [دستور کلی](README_FA.md)", "- [دفتر همهٔ تسک‌ها](tasks.json)",
                "- [شرح پیشرفت](../PROGRESS_FA.md)", "- [وضعیت پروژه](../../PROJECT_STATE.json)", "",
                "وجود فایل خصوصی/گزارش قدیمی به‌معنی آزمون تازه نیست؛ مرحلهٔ L10 را دوباره اعمال نکنید.", ""]
    rendered = "\n".join(markdown)
    snapshot["current_sha256"] = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
    atomic_write(root / CURRENT, rendered)
    atomic_write(root / SNAPSHOT, json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n")


def check_saved(root: Path, registry: dict, state: dict) -> list[str]:
    errors = validate_registry(root, registry, state)
    if errors:
        return errors
    path = root / SNAPSHOT
    if not path.is_file() or not (root / CURRENT).is_file():
        return errors + ["Saved continuation summary is missing; checkpoint required"]
    saved = read_json(path)
    if not isinstance(saved, dict) or saved.get("format") != FORMAT:
        return errors + ["Invalid continuation snapshot format"]
    if not isinstance(saved.get("inputs_sha256"), dict) or any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in saved.get("inputs_sha256", {}).items()):
        return errors + ["Invalid continuation source hashes"]
    if saved.get("active_task") != registry.get("active_task"):
        errors.append("Snapshot active task is stale")
    if saved.get("updated_at_utc") != state.get("updated_at_utc"):
        errors.append("Snapshot and project state belong to different checkpoints")
    if state_digest(state) != saved.get("state_sha256"):
        errors.append("Project state changed after continuation checkpoint")
    if hashlib.sha256((root / CURRENT).read_bytes()).hexdigest() != saved.get("current_sha256"):
        errors.append("Generated current instructions differ from the saved summary")
    old, new = saved.get("inputs_sha256", {}), source_hashes(root)
    changed = sorted(path for path in old.keys() | new.keys() if old.get(path) != new.get(path))
    if changed:
        errors.append("Changed since checkpoint: " + ", ".join(changed[:12])
                      + (f" (+{len(changed)-12} more)" if len(changed) > 12 else ""))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check saved instructions/state/source freshness; writes nothing")
    parser.add_argument("--task", help="Show one task's saved detailed continuation card")
    args = parser.parse_args()
    try:
        registry, state = read_json(ROOT / REGISTRY), read_json(ROOT / "PROJECT_STATE.json")
        problems = validate_registry(ROOT, registry)
        if not isinstance(state, dict):
            problems.append("Project state must be an object")
        if problems:
            for problem in problems:
                print("ERROR:", problem)
            return 1
        tasks = {task["id"]: task for task in registry["tasks"]}
        selected = args.task or registry["active_task"]
        if selected not in tasks:
            parser.error(f"Unknown task {selected}")
        task = tasks[selected]
        print(f"{selected}: {task['title']} [{task['status']}]")
        print("Guide:", task["runbook"])
        print("Latest:", task["last_detail"])
        print("Next:", task["next_action"])
        print("Dependencies:", ", ".join(task["depends_on"]) or "none")
        for label in ("read_first", "inputs", "outputs", "validation", "evidence"):
            print(label + ":")
            for value in task[label]:
                print("  -", value)
        if args.check:
            errors = check_saved(ROOT, registry, state)
            for error in errors:
                print("ERROR:", error)
            if errors:
                return 1
            print("Continuation instructions, state and source snapshot agree.")
        else:
            print("Run --check before continuing; no files were changed.")
        # Availability is a live observation, separate from historical validation.
        for relative in ("private/base-us-10.z64", "private/messages-catalog.json", "private/toolchain/activate.sh"):
            if not (ROOT / relative).is_file():
                print("UNAVAILABLE (not a test result):", relative)
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("Continuation unavailable:", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
