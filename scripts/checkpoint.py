#!/usr/bin/env python3
"""Refresh durable, credential-free project state after each real milestone."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ootfa.translation import translation_stats, TRANSLATION_FORMAT
from ootfa.checksum import verify_crc6105
from resume import sync_resume


def describe(relative: str) -> dict:
    path = ROOT / relative
    if not path.is_file():
        return {"path": relative, "exists": False}
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return {"path": relative, "exists": True, "bytes": path.stat().st_size,
            "sha256": digest.hexdigest()}


def main() -> None:
    target = ROOT / "PROJECT_STATE.json"
    state = json.loads(target.read_text()) if target.exists() else {}
    state.update({
        "format": "ootfa-checkpoint-v1",
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "goal": "Complete original N64 OoT Persian translation with Vazirmatn and native RTL",
        "source_revision": "14759abf9abb4295de142cdc1452998630ea70fb",
        "resume_document": "docs/PROGRESS_FA.md",
    })
    state.setdefault("complete_translation", False)
    state.setdefault("native_proof", {"messages": 7, "pages": 19, "in_game_persian_verified": False})
    state.setdefault("next_step", "Create a new save using deterministic emulator input and inspect actual opening Persian dialogue")
    validation = ROOT / "private/emulator/persian-validation.json"
    if validation.exists():
        observed = json.loads(validation.read_text())
        state["emulator_validation"] = observed
        state["native_proof"]["in_game_persian_verified"] = bool(observed.get("persian_observed"))
        state["native_proof"]["all_proof_pages_verified"] = bool(observed.get("all_proof_pages_verified"))
    paths = ["private/base-us-10.z64", "private/base-pal-11.z64", "private/ootfa-proof.z64",
             "private/ootfa-proof.bps", "private/ootfa-proof.optimized.bps",
             "private/baseline-build.json", "private/ootfa-proof-build.json",
             "private/messages-catalog.json", "private/emulator/run.py",
             "patches/ootfa-opening-proof-v0.1.bps", "patches/ootfa-opening-proof-v0.1.json",
             "patches/ootfa-native-name-v0.2.bps", "patches/ootfa-native-name-v0.2.json",
             "patches/ootfa-supported-bank-v0.3.bps", "patches/ootfa-supported-bank-v0.3.json",
             "patches/ootfa-ui-sample-v0.4.bps", "patches/ootfa-ui-sample-v0.4.json",
             "private/checkpoints/oot-build-trees.tar.gz", "private/checkpoints/project.bundle",
             "private/ootfa-v2-name.z64", "private/ootfa-v2-build.json",
             "private/ootfa-v2-name.optimized.bps", "private/ootfa-v2-generated/manifest.json",
             "private/ootfa-v2-supported.z64", "private/ootfa-v2-supported-build.json",
             "private/ootfa-v2-supported.optimized.bps", "private/ootfa-v2-supported-readback.json",
             "private/ootfa-v2-ui.z64", "private/ootfa-v2-ui-build.json",
             "private/ootfa-v2-ui.optimized.bps", "private/ootfa-v2-ui-readback.json",
             "private/ui-font/simple-labels-v1/manifest.json", "private/ui-font/simple-labels-v1/fit-report.json",
             "private/native-stream-v2/corpus-fit/summary.json",
             "private/ootfa-v2-ui-raqm.z64", "private/ootfa-v2-ui-raqm-build.json",
             "private/ootfa-v2-ui-raqm-readback.json",
             "private/ui-font/simple-labels-raqm-v1/manifest.json",
             "private/ui-font/simple-labels-raqm-v1/fit-report.json",
             "private/native-stream-v3/corpus_fit.py",
             "private/native-stream-v3/corpus-fit/summary.json",
             "private/v3-incomplete-before-ink-fix/ootfa-v3-build.json",
             "private/v3-incomplete-before-ink-fix/ootfa-v3-selection.json",
             "private/ootfa-v3-sample-20261030.z64",
             "private/ootfa-v3-sample-20261030-build.json",
             "private/ootfa-v3-sample-20261030-readback.json",
             "private/ootfa-v3-sample-20261030-ui-readback.json",
             "private/ootfa-v3-sample-20261030-generated/manifest.json",
             "private/ui-font/sample-20261030-raqm/manifest.json",
             "private/ui-font/sample-20261030-raqm/reference-comparison.json",
             "patches/ootfa-test-sample-v0.5.bps", "patches/ootfa-test-sample-v0.5.json",
             "patches/ootfa-test-sample-v0.5.zip",
             "private/user-test-packets/ootfa-v3-sample-20261030/manifest.json",
             "private/user-test-packets/ootfa-v3-sample-20261030/packet-validation.json",
             "private/emulator/v3-sample-20261030-validation.json",
             "private/ootfa-v4-sample-20261101.z64",
             "private/ootfa-v4-sample-20261101-build.json",
             "private/ootfa-v4-sample-20261101-readback.json",
             "private/ootfa-v4-sample-20261101-ui-readback.json",
             "private/ootfa-v4-sample-20261101-generated/manifest.json",
             "private/emulator/v4-sample-20261101-validation.json",
             "private/user-test-packets/ootfa-v4-sample-20261101/manifest.json",
             "private/user-test-packets/ootfa-v4-sample-20261101/packet-validation.json",
             "patches/ootfa-test-sample-v0.6.bps", "patches/ootfa-test-sample-v0.6.json",
             "patches/ootfa-test-sample-v0.6.zip",
             "private/ootfa-v5-sample-20261101.z64",
             "private/ootfa-v5-sample-20261101-build.json",
             "private/ootfa-v5-sample-20261101-readback.json",
             "private/ootfa-v5-sample-20261101-ui-readback.json",
             "private/ootfa-v5-sample-20261101-generated/manifest.json",
             "private/ootfa-v5-fit-20261101-a2-generated/manifest.json",
             "private/emulator/v5-sample-20261101-validation.json",
             "private/emulator/v07-sign-validation.json",
             "private/emulator/v07-sword-attempts.json",
             "private/emulator/v07-sword-readonly-diagnostic.json",
             "private/checkpoints/v07-sample-20261101/manifest.json",
             "private/user-test-packets/ootfa-v5-sample-20261101/manifest.json",
             "private/user-test-packets/ootfa-v5-sample-20261101/packet-validation.json",
             "patches/ootfa-test-sample-v0.7.bps", "patches/ootfa-test-sample-v0.7.json",
             "patches/ootfa-test-sample-v0.7.zip",
             "private/ootfa-v6-fit-20261101-a1-generated/manifest.json",
             "private/ui-v08-expanded-a2/manifest.json",
             "private/title-v08-ready-r2/manifest.json",
             "private/name-v1-validation-20261101.json",
             "private/reviews/v08-shaping-font-audit-20261101/report.json",
             "private/ocarina-v08-source-audit-20261101.json",
             "private/ootfa-v6-sample-20261103-a2.z64",
             "private/ootfa-v6-sample-20261103-a2-build.json",
             "private/ootfa-v6-sample-20261103-a2-readback.json",
             "private/ootfa-v6-sample-20261103-a2-ui-readback.json",
             "private/ootfa-v6-sample-20261103-a2-generated/manifest.json",
             "private/emulator/v08-a2-validation-20261103.json",
             "private/emulator/v08-photo-id-correction-20261103.json",
             "private/emulator/v08-name-scenario/bounded-a3-result-20261103.json",
             "private/emulator/runs/v08-a2-boot-final-4mb/evidence.json",
             "private/emulator/v08-name-scenario/final-checkpoint-20261103.json",
             "private/checkpoints/v08-boot-blocker-20261103/manifest.json",
             "private/checkpoints/v08-a2-host-20261103/manifest.json",
             "private/checkpoints/v08-a2-built-20261103/manifest.json",
             "private/checkpoints/v08-a2-runtime-20261103/manifest.json",
             "translation-policy/helper-cb61ded3/manifest.json",
             "translations/helper-retranslation-20261103/progress.json",
             "private/title-v08-fontless-v2-a2/manifest.json",
             "private/name-v2-atlas-20261103-a1/manifest.json",
             "private/name-v2-hooks-20261103-a1/manifest.json",
             "private/name-v2-validation-20261103/report.json",
             "private/reviews/pal11-baseline-20261102/record.json",
             "private/reviews/pal11-port-foundation-20261103-final/manifest.json"]
    paths += ["private/ootfa-v7-cluster-20261104-a3.z64",
              "private/ootfa-v7-cluster-20261104-a3-build.json",
              "private/ootfa-v7-cluster-20261104-a3-readback.json",
              "private/ootfa-v7-cluster-20261104-a3-ui-readback.json",
              "private/emulator/v7-cluster-runtime-20261104.json",
              "private/cluster-fit-20261104-a4/fit-report.json",
              "patches/ootfa-cluster-v0.8-alpha1.zip",
              "patches/ootfa-cluster-v0.8-alpha1/sample.bps",
              "patches/ootfa-cluster-v0.8-alpha1/manifest.json"]
    paths += ["private/font-choice-fit-20261104-c3/fit-report.json",
              "private/ootfa-v9-fontchoice-20261104-a2.z64",
              "private/ootfa-v9-fontchoice-20261104-a2-build.json",
              "private/ootfa-v9-fontchoice-20261104-a2-readback.json",
              "private/ootfa-v9-fontchoice-20261104-a2-ui-readback.json",
              "review/font-dimensions-20261104.json",
              "patches/ootfa-cluster-v0.8-alpha2.zip",
              "patches/ootfa-cluster-v0.8-alpha2/sample.bps",
              "patches/ootfa-cluster-v0.8-alpha2/manifest.json"]
    state["artifacts"] = [describe(path) for path in paths]
    # Reports and bytecode can survive when uncommitted implementation source
    # does not. Keep actual source availability distinct from build claims.
    state["continuation_sources"] = [describe(path) for path in (
        "src/ootfa/stream_v3.py", "native/oot_v3/prepare.py",
        "src/ootfa/ui_font_raqm.py", "native/ui_adapter_raqm/build_raqm.py",
        "native/oot_v4/prepare.py", "native/oot_v4/build.py", "native/oot_v4/ootfa_v4_runtime.inc",
        "native/oot_v5/prepare.py", "native/oot_v5/build.py", "native/oot_v5/ootfa_v5_runtime.inc",
        "native/oot_v5/name_metrics.py", "native/oot_v5/supported-ids.json",
        "src/ootfa/rom_padding.py", "native/scripted_input.c", "scripts/emulator_fixture.py",
        "src/ootfa/stream_v4.py", "src/ootfa/numeric_runs.py", "src/ootfa/shaping_v2.py",
        "src/ootfa/font_profile_v2.py", "src/ootfa/player_name.py", "src/ootfa/ui_textures_v2.py",
        "native/oot_v6/prepare.py", "native/oot_v6/build.py", "native/oot_v6/ootfa_v6_runtime.inc",
        "native/persian_name_v1/core.inc", "native/persian_name_v1/file_select.inc",
        "native/persian_name_v1/prepare.py", "native/title_fa_v1/build.py",
        "native/ui_textures_v2/install.py",
        "native/oot_v6a2/prepare.py", "native/oot_v6a2/build.py",
        "native/oot_v6a2/ootfa_v6_runtime.inc", "native/oot_v6a2/extras.py",
        "native/persian_name_v2/core.inc", "native/persian_name_v2/file_select.inc",
        "native/persian_name_v2/prepare.py", "native/persian_name_v2/font_bank.py",
        "native/title_fa_v2/build.py", "native/oot_pal_v1/pal_catalog.py",
        "native/oot_pal_v1/source_proposal.py", "native/oot_pal_v1/region_audit.py")]
    proof = ROOT / "private/ootfa-proof.z64"
    state["proof_crc6105_matches"] = verify_crc6105(proof.read_bytes()) if proof.exists() else None
    catalog = ROOT / "private/messages-catalog.json"
    files = []
    combined = {"format": TRANSLATION_FORMAT, "entries": []}
    for path in sorted((ROOT / "translations/fa").glob("*.json")):
        batch = json.loads(path.read_text(encoding="utf-8"))
        if batch.get("format") == TRANSLATION_FORMAT:
            combined["entries"].extend(batch["entries"])
            files.append(describe(str(path.relative_to(ROOT))))
    state["translation_files"] = files
    for assignment in state.get("translation_assignments", []):
        path = ROOT / assignment["output"]
        count = len(json.loads(path.read_text())["entries"]) if path.exists() else 0
        assignment["saved_messages"] = count
        assignment["status"] = "draft_batch_complete" if count == assignment["expected_messages"] else "partial"
    if catalog.exists():
        state["translation_coverage"] = translation_stats(json.loads(catalog.read_text()), combined)
    active_bank = ROOT / 'translations/cluster-bank-20261103/dialogue-fa-drafts.json'
    revisions = active_bank.with_name('fit-revisions.json')
    if active_bank.exists() and revisions.exists() and catalog.exists():
        state['legacy_translation_files'] = files
        state['legacy_translation_coverage'] = state['translation_coverage']
        active = {e['id']: e for e in json.loads(active_bank.read_text())['entries']}
        active.update({e['id']: e for e in json.loads(revisions.read_text())['entries']})
        state['translation_files'] = [describe(str(p.relative_to(ROOT))) for p in (active_bank, revisions)]
        state['translation_coverage'] = translation_stats(json.loads(catalog.read_text()),
            {'format': TRANSLATION_FORMAT, 'entries': list(active.values())})
        state['active_translation_bank'] = 'translations/cluster-bank-20261103/provenance.json'
    state["temporary_build_trees"] = {
        str(path): path.exists() for path in map(Path, ["/tmp/zelda-oot-reference", "/tmp/zelda-oot-persian", "/tmp/zelda-oot-v2", "/tmp/zelda-oot-v2-supported"])
    }
    v2_build = ROOT / "private/ootfa-v2-build.json"
    if v2_build.exists():
        build_record = json.loads(v2_build.read_text())
        v2 = state.setdefault("native_v2", {})
        v2["build"] = build_record
        v2["rom_built"] = True
        v2["status"] = build_record["status"]
        v2_rom = ROOT / build_record["target_path"]
        v2["crc6105_matches"] = verify_crc6105(v2_rom.read_bytes()) if v2_rom.exists() else None
        v2_validation = ROOT / "private/emulator/v2-validation.json"
        if v2_validation.exists():
            observation = json.loads(v2_validation.read_text())
            if observation.get("rom_sha256") != build_record["target_sha256"]:
                raise ValueError("v2 observation belongs to a different ROM")
            v2["emulator_validation"] = observation
            v2["gameplay_verified"] = bool(observation.get("persian_name_dialogue_observed"))
    supported_build = ROOT / "private/ootfa-v2-supported-build.json"
    if supported_build.exists():
        build_record = json.loads(supported_build.read_text())
        supported = state.setdefault("native_v2_supported", {})
        supported["build"] = build_record
        supported["status"] = build_record["status"]
        supported_rom = ROOT / build_record.get("target_path", "private/ootfa-v2-supported.z64")
        supported["crc6105_matches"] = verify_crc6105(supported_rom.read_bytes()) if supported_rom.exists() else None
        observation_path = ROOT / "private/emulator/v2-supported-validation.json"
        if observation_path.exists():
            observation = json.loads(observation_path.read_text())
            if observation.get("rom_sha256") != build_record.get("target_sha256"):
                raise ValueError("Supported-bank observation belongs to a different ROM")
            supported["emulator_validation"] = observation
            supported["opening_gameplay_verified"] = bool(observation.get("persian_dialogues_observed"))
    ui_build = ROOT / "private/ootfa-v2-ui-build.json"
    if ui_build.exists():
        build_record = json.loads(ui_build.read_text())
        ui = state.setdefault("native_ui", {})
        ui["build"] = {key: value for key, value in build_record.items()
                       if key not in {"immutable_snapshot", "installation_plan"}}
        ui["installed_label_ids"] = [row["id"] for row in build_record.get("installation_plan", [])]
        ui_rom = ROOT / build_record["target_path"]
        ui["crc6105_matches"] = verify_crc6105(ui_rom.read_bytes()) if ui_rom.exists() else None
        observation_path = ROOT / "private/emulator/v2-ui-validation.json"
        if observation_path.exists():
            observation = json.loads(observation_path.read_text())
            if observation.get("rom_sha256") != build_record["target_sha256"]:
                raise ValueError("UI observation belongs to a different ROM")
            ui["emulator_validation"] = observation
            ui["persian_ui_observed"] = bool(observation.get("persian_ui_observed"))
    sample_build = ROOT / 'private/ootfa-v3-sample-20261030-build.json'
    if sample_build.exists():
        build_record = json.loads(sample_build.read_text())
        sample = state.setdefault('sample_20261030', {})
        sample['pipeline_status'] = build_record['status']
        sample['build'] = {key: value for key, value in build_record.items()
                           if key not in {'immutable_snapshot', 'generated_snapshot', 'installation_plan'}}
        sample['status'] = build_record['status']
        sample_rom = ROOT / build_record.get('target_path', 'private/ootfa-v3-sample-20261030.z64')
        verified = (build_record['status'] == 'built-all-selected-streams-verified-awaiting-gameplay'
                    and sample_rom.is_file() and build_record.get('target_sha256') == describe(str(sample_rom.relative_to(ROOT))).get('sha256')
                    and verify_crc6105(sample_rom.read_bytes()))
        sample['rom_built'] = bool(verified)
        sample['installed_label_ids'] = [row['id'] for row in build_record.get('installation_plan', [])]
        if verified:
            state['latest_development_rom'] = {'path': str(sample_rom.relative_to(ROOT)),
                                               'sha256': build_record['target_sha256'], 'complete_translation': False}
        observed_path = ROOT / 'private/emulator/v3-sample-20261030-validation.json'
        if observed_path.exists():
            observation = json.loads(observed_path.read_text())
            if observation.get('rom_sha256') != build_record.get('target_sha256'):
                raise ValueError('Sample observation belongs to a different ROM')
            sample['emulator_validation'] = observation
            sample['in_game_verified'] = bool(observation.get('scoped_persian_observed'))
            if verified and sample['in_game_verified']:
                sample['status'] = 'built-readback-and-scoped-gameplay-verified-user-test-ready'
    # Historical sample refresh above must not replace the newest verified ROM
    # with v0.5. Keep data verification distinct from scoped gameplay evidence.
    v5_build = ROOT / "private/ootfa-v5-sample-20261101-build.json"
    if v5_build.exists():
        build_record = json.loads(v5_build.read_text())
        sample = state.setdefault("sample_v07", {})
        sample["pipeline_status"] = build_record["status"]
        sample["build_record"] = describe(str(v5_build.relative_to(ROOT)))
        sample["rom"] = describe(build_record["target_path"])
        sample_rom = ROOT / build_record["target_path"]
        verified = (build_record["status"] == "built-all-selected-streams-verified-awaiting-gameplay"
                    and sample["rom"].get("sha256") == build_record["target_sha256"]
                    and verify_crc6105(sample_rom.read_bytes()))
        sample["rom_hash_and_crc_verified"] = bool(verified)
        if verified:
            state["latest_development_rom"] = {
                "path": build_record["target_path"], "sha256": build_record["target_sha256"],
                "complete_translation": False}
        observed_path = ROOT / "private/emulator/v5-sample-20261101-validation.json"
        if observed_path.exists():
            observation = json.loads(observed_path.read_text())
            if observation.get("rom_sha256") != build_record["target_sha256"]:
                raise ValueError("v0.7 observation belongs to a different ROM")
            sample["emulator_validation"] = observation
            sample["scoped_in_game_verified"] = bool(observation.get("scoped_persian_observed"))
    # A built development candidate is separate from the last packaged sample.
    # Never let the historical refresh above silently select v0.7 over this ROM.
    a2_build = ROOT / "private/ootfa-v6-sample-20261103-a2-build.json"
    if a2_build.exists():
        build_record = json.loads(a2_build.read_text())
        sample = state.setdefault("v08_work", {})
        sample["a2_build_record"] = describe(str(a2_build.relative_to(ROOT)))
        sample["a2_rom"] = describe(build_record["target_path"])
        sample_rom = ROOT / build_record["target_path"]
        verified = (build_record["status"] == "built-all-selected-streams-verified-awaiting-gameplay"
                    and sample["a2_rom"].get("sha256") == build_record.get("target_sha256")
                    and sample_rom.is_file() and verify_crc6105(sample_rom.read_bytes()))
        sample["a2_built"] = bool(verified)
        sample["a2_rom_hash_and_crc_verified"] = bool(verified)
        if verified:
            state["latest_development_rom"] = {
                "path": build_record["target_path"], "sha256": build_record["target_sha256"],
                "complete_translation": False, "packaged": False}
        observed_path = ROOT / "private/emulator/v08-a2-validation-20261103.json"
        if observed_path.exists():
            observation = json.loads(observed_path.read_text())
            if observation.get("rom_sha256") != build_record.get("target_sha256"):
                raise ValueError("v0.8 a2 observation belongs to a different ROM")
            sample["a2_runtime_evidence"] = describe(str(observed_path.relative_to(ROOT)))
            sample["a2_scoped_boot_observed"] = bool(observation.get("persian_title_observed_4mb"))
            # Title observation is intentionally not a gameplay/save/device pass.
    cluster_build = ROOT / 'private/ootfa-v7-cluster-20261104-a3-build.json'
    if cluster_build.exists():
        build_record = json.loads(cluster_build.read_text())
        sample_rom = ROOT / build_record.get('target_path', 'private/ootfa-v7-cluster-20261104-a3.z64')
        verified = (build_record['status'] == 'built-all-selected-streams-verified-awaiting-gameplay'
                    and sample_rom.is_file()
                    and describe(str(sample_rom.relative_to(ROOT))).get('sha256') == build_record.get('target_sha256')
                    and verify_crc6105(sample_rom.read_bytes()))
        sample = state.setdefault('cluster_bank', {})
        sample['build_record'] = describe(str(cluster_build.relative_to(ROOT)))
        sample['rom_hash_and_crc_verified'] = bool(verified)
        if verified:
            state['latest_development_rom'] = {'path': str(sample_rom.relative_to(ROOT)),
                'sha256': build_record['target_sha256'], 'complete_translation': False,
                'packaged': (ROOT / 'patches/ootfa-cluster-v0.8-alpha1.zip').is_file()}
        observed = ROOT / 'private/emulator/v7-cluster-runtime-20261104.json'
        if observed.exists():
            observation = json.loads(observed.read_text())
            if observation.get('rom_sha256') != build_record.get('target_sha256'):
                raise ValueError('Cluster observation belongs to another ROM')
            sample['runtime_evidence'] = describe(str(observed.relative_to(ROOT)))
            sample['scoped_linux_4mb_boot_and_opening_observed'] = bool(observation.get('scoped_opening_observed_4mb'))
    font_build = ROOT / 'private/ootfa-v9-fontchoice-20261104-a2-build.json'
    if font_build.exists():
        build_record = json.loads(font_build.read_text())
        sample_rom = ROOT / build_record.get('target_path', 'private/ootfa-v9-fontchoice-20261104-a2.z64')
        verified = (build_record['status'] == 'built-all-selected-streams-verified-awaiting-gameplay'
                    and sample_rom.is_file()
                    and describe(str(sample_rom.relative_to(ROOT))).get('sha256') == build_record.get('target_sha256')
                    and verify_crc6105(sample_rom.read_bytes()))
        sample = state.setdefault('font_choice_20261104', {})
        sample['build_record'] = describe(str(font_build.relative_to(ROOT)))
        sample['pipeline_status'] = build_record['status']
        sample['rom_hash_and_crc_verified'] = bool(verified)
        sample['new_emulator_runs'] = 0
        packet = ROOT / 'patches/ootfa-cluster-v0.8-alpha2/manifest.json'
        packaged = False
        if verified and packet.is_file():
            manifest = json.loads(packet.read_text())
            packaged = (manifest.get('target_sha256') == build_record.get('target_sha256')
                        and (ROOT / 'patches/ootfa-cluster-v0.8-alpha2.zip').is_file())
        sample['packaged'] = bool(packaged)
        if verified:
            state['latest_development_rom'] = {'path': str(sample_rom.relative_to(ROOT)),
                'sha256': build_record['target_sha256'], 'complete_translation': False,
                'packaged': bool(packaged), 'new_emulator_runs_this_stage': 0}
    font_build = ROOT / 'private/ootfa-v10-v07font-20261104-a1-build.json'
    if font_build.exists():
        build_record = json.loads(font_build.read_text())
        sample_rom = ROOT / build_record.get('target_path', 'private/ootfa-v10-v07font-20261104-a1.z64')
        verified = (build_record['status'] == 'built-all-selected-streams-verified-awaiting-gameplay'
                    and sample_rom.is_file()
                    and describe(str(sample_rom.relative_to(ROOT))).get('sha256') == build_record.get('target_sha256')
                    and verify_crc6105(sample_rom.read_bytes()))
        sample = state.setdefault('font_v07_restore_20261104', {})
        sample['build_record'] = describe(str(font_build.relative_to(ROOT)))
        sample['pipeline_status'] = build_record['status']
        sample['rom_hash_and_crc_verified'] = bool(verified)
        sample['new_emulator_runs'] = 0
        packet = ROOT / 'patches/ootfa-cluster-v0.8-alpha3/manifest.json'
        packaged = False
        if verified and packet.is_file():
            manifest = json.loads(packet.read_text())
            packaged = (manifest.get('target_sha256') == build_record.get('target_sha256')
                        and (ROOT / 'patches/ootfa-cluster-v0.8-alpha3.zip').is_file())
        sample['packaged'] = bool(packaged)
        if verified:
            state['latest_development_rom'] = {'path': str(sample_rom.relative_to(ROOT)),
                'sha256': build_record['target_sha256'], 'complete_translation': False,
                'packaged': bool(packaged), 'new_emulator_runs_this_stage': 0}
    fit_summary = ROOT / "private/native-stream-v2/corpus-fit/summary.json"
    if fit_summary.exists():
        state["native_v2_corpus_fit"] = json.loads(fit_summary.read_text())
    # Task cards are the authoritative operational next action. Save source and
    # instruction fingerprints so a resumed session can detect unsaved drift.
    sync_resume(ROOT, state)
    temporary = target.with_suffix(".json.tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        stream.write(json.dumps(state, ensure_ascii=False, indent=2) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(target)
    journal = ROOT / "private/checkpoints/events.jsonl"
    journal.parent.mkdir(parents=True, exist_ok=True)
    with journal.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(state, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"checkpoint": str(target), "translation_coverage": state.get("translation_coverage"),
                      "proof_crc6105_matches": state["proof_crc6105_matches"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
