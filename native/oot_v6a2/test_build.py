"""Stage and artifact integrity checks for the resumable v5 sample pipeline.

These fixtures contain no game data and do not invoke make or a generator.
Changing a staged runtime must fail even when message streams remain unchanged.
"""
from contextlib import ExitStack
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
SPEC = importlib.util.spec_from_file_location("ootfa_v6_sample_pipeline_tested", HERE / "build.py")
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


class SamplePipelineChecks(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.output = self.root / "generated"
        self.target = self.root / "build-tree"
        self.textures = self.root / "textures"
        self.record = self.root / "build.json"
        self.rom = self.root / "sample.z64"
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        for name, value in (("OUTPUT", self.output), ("TARGET", self.target),
                            ("TEXTURES", self.textures), ("RECORD", self.record),
                            ("ROM", self.rom)):
            self.stack.enter_context(patch.object(builder, name, value))

    @staticmethod
    def write(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def staged_files(self):
        generated = {
            "manifest.json": json.dumps({"messages": [{"id": "0x1095"}]}).encode(),
            "stream-0x1095.json": b'{"data_hex":"02"}',
            "font/font.json": b'{"glyph_count":1}',
            "font/glyphs.i4": bytes([0xFF]) * 128,
            "stock-name-metrics.json": b'{"metrics":[]}',
            "z_message.c": b"patched message source\n",
            "message_data.h": b"generated message bank\n",
            "ootfa_v6_runtime.inc": b"reviewed native runtime\n",
            "ootfa_v6_data.inc": b"generated native data\n",
        }
        for name, data in generated.items():
            self.write(self.output / name, data)
        for name in ("z_message.c", "ootfa_v6_runtime.inc", "ootfa_v6_data.inc"):
            self.write(self.target / "src/code" / name, generated[name])
        self.write(self.target / builder.EXTRACTED_PATH, generated["message_data.h"])
        self.write(self.target / "Makefile", b"fixture with unchanged compiler flags\n")
        plan = []
        for index in range(34):
            name = f"label-{index}.png"
            # The snapshot boundary checks bytes/hashes; conversion is exercised
            # independently in the adapter tests and actual ROM readback.
            data = b"png fixture " + str(index).encode()
            png, binary = self.textures / name, self.textures / f"label-{index}.ia8"
            self.write(png, data)
            self.write(binary, bytes([index]))
            relative = "extracted/ntsc-1.0/assets/textures/title_static/" + name
            self.write(self.target / relative, data)
            plan.append({"id": f"fixture.{index}", "target_png": relative,
                         "png_path": str(png), "png_sha256": hashlib.sha256(data).hexdigest(),
                         "binary_path": str(binary),
                         "binary_sha256": hashlib.sha256(bytes([index])).hexdigest()})
        return plan

    def test_build_and_verify_without_generate_refuse_before_snapshot_or_writes(self):
        for stage in ("build", "verify"):
            with self.subTest(stage=stage), \
                    patch.object(builder, "snapshot", side_effect=AssertionError("must reject before snapshot")), \
                    patch.object(builder, "save", side_effect=AssertionError("must reject before writes")), \
                    patch.object(builder, "make", side_effect=AssertionError("must reject before make")):
                with self.assertRaises((ValueError, FileNotFoundError)):
                    builder.run(stage, self.target)
            self.assertFalse(self.record.exists())
            self.assertFalse(self.target.exists())
            self.assertFalse(self.rom.exists())

    def test_incomplete_generate_record_never_reaches_build_or_readback(self):
        for status in ("planned-not-generated", "cloned-not-generated"):
            for stage in ("build", "verify"):
                record = {"status": status, "selected_id_sha256": builder.IDS_SHA,
                          "build_tree": str(self.target), "immutable_snapshot": {}}
                self.record.write_text(json.dumps(record))
                with self.subTest(stage=stage, status=status), \
                        patch.object(builder, "selected_ids", return_value=["0x1095"]), \
                        patch.object(builder, "translation_files", return_value=[]), \
                        patch.object(builder, "snapshot", return_value={}), \
                        patch.object(builder, "check_snapshot", return_value=None), \
                        patch.object(builder, "generated_summary", side_effect=AssertionError("generation incomplete")), \
                        patch.object(builder, "make", side_effect=AssertionError("generation incomplete")), \
                        patch.object(builder, "verify_readback", side_effect=AssertionError("generation incomplete")):
                    with self.assertRaises((ValueError, FileNotFoundError)):
                        builder.run(stage, self.target)
                self.assertFalse(self.rom.exists())

    def test_installed_sources_and_34_pngs_have_immutable_snapshots(self):
        plan = self.staged_files()
        expected = builder.generated_snapshot(plan)
        builder.check_generated_snapshot(expected)
        installed = [self.target / "src/code" / name for name in (
            "z_message.c", "ootfa_v6_runtime.inc", "ootfa_v6_data.inc")]
        installed += [self.target / builder.EXTRACTED_PATH, self.target / "Makefile"]
        installed += [self.target / row["target_png"] for row in plan]
        for path in installed:
            with self.subTest(path=path.relative_to(self.target)):
                original = path.read_bytes()
                # Equal length distinguishes content hashing from size checks.
                changed = bytes([original[0] ^ 1]) + original[1:]
                path.write_bytes(changed)
                with self.assertRaises((ValueError, FileNotFoundError)):
                    builder.check_generated_snapshot(expected)
                path.write_bytes(original)
        builder.check_generated_snapshot(expected)

    def test_new_generated_file_and_changed_texture_sources_refuse(self):
        plan = self.staged_files()
        expected = builder.generated_snapshot(plan)
        extra = self.output / "unexpected.inc"
        extra.write_bytes(b"unreviewed generated input")
        with self.assertRaises((ValueError, FileNotFoundError)):
            builder.check_generated_snapshot(expected)
        extra.unlink()
        for key in ("png_path", "binary_path"):
            path = Path(plan[0][key])
            original = path.read_bytes()
            with self.subTest(key=key):
                path.write_bytes(original + b"changed")
                with self.assertRaises((ValueError, FileNotFoundError)):
                    builder.check_generated_snapshot(expected)
                path.write_bytes(original)
        builder.check_generated_snapshot(expected)

    def test_generated_runtime_atlas_manifest_and_stream_are_frozen(self):
        expected = builder.generated_snapshot(self.staged_files())
        for name in ("ootfa_v6_runtime.inc", "ootfa_v6_data.inc", "z_message.c", "message_data.h",
                     "font/glyphs.i4", "font/font.json", "manifest.json", "stream-0x1095.json",
                     "stock-name-metrics.json"):
            path = self.output / name
            original = path.read_bytes()
            with self.subTest(name=name):
                path.write_bytes(original + b"changed")
                with self.assertRaises((ValueError, FileNotFoundError)):
                    builder.check_generated_snapshot(expected)
                path.write_bytes(original)
        builder.check_generated_snapshot(expected)

    def test_missing_or_linked_installed_file_refuses_even_with_equal_contents(self):
        expected = builder.generated_snapshot(self.staged_files())
        path = self.target / builder.EXTRACTED_PATH
        data = path.read_bytes()
        path.unlink()
        with self.assertRaises((ValueError, FileNotFoundError)):
            builder.check_generated_snapshot(expected)
        path.write_bytes(data)
        original = self.root / "same-content-bank.h"
        original.write_bytes(data)
        path.unlink()
        path.symlink_to(original)
        with self.assertRaises((ValueError, FileNotFoundError)):
            builder.check_generated_snapshot(expected)

    def test_initial_snapshot_refuses_wrong_installed_runtime_or_png(self):
        plan = self.staged_files()
        runtime = self.target / "src/code/ootfa_v6_runtime.inc"
        original = runtime.read_bytes()
        runtime.write_bytes(b"unreviewed runtime\n")
        with self.assertRaises((ValueError, FileNotFoundError)):
            builder.generated_snapshot(plan)
        runtime.write_bytes(original)
        png = self.target / plan[0]["target_png"]
        png.write_bytes(b"unselected texture")
        with self.assertRaises((ValueError, FileNotFoundError)):
            builder.generated_snapshot(plan)


if __name__ == "__main__":
    unittest.main()
