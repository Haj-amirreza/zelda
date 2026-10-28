"""Reconstructed adapter checks; no Nintendo assets, ROM build or cached code."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import build_raqm as adapter
from ootfa import ui_font_raqm


ROOT = Path(__file__).resolve().parents[2]
FONT = ROOT / "assets/fonts/Vazirmatn-Regular.ttf"


class RAQMBuildChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.directory = Path(cls.temporary.name) / "generated"
        cls.manifest = ui_font_raqm.compile_catalog(ROOT / "translations/fa/ui-labels.json", FONT,
                                                   cls.directory, min_font_size=10)
        cls.catalog = json.loads((ROOT / "translations/fa/ui-labels.json").read_text())
        cls.inventory = json.loads(adapter.core.ASSETS.read_text())

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_input_and_combining_marks_are_preserved(self):
        self.assertEqual(adapter.validate_logical_entries(self.manifest, self.catalog), 5)
        manifest = deepcopy(self.manifest)
        entry = next(row for row in manifest["entries"] if row["id"] == "file_select.slot_1")
        entry["logical"] = entry["logical"].replace("\u0654", "")
        entry["logical_sha256"] = hashlib.sha256(entry["logical"].encode()).hexdigest()
        with self.assertRaisesRegex(ValueError, "original catalog"):
            adapter.validate_logical_entries(manifest, self.catalog)
        manifest = deepcopy(self.manifest)
        entry = next(row for row in manifest["entries"] if row["id"] == "file_select.slot_1")
        entry["metrics"]["combining_marks"] = []
        with self.assertRaisesRegex(ValueError, "mark metadata"):
            adapter.validate_logical_entries(manifest, self.catalog)

    def test_manual_shaping_and_per_label_capability_changes_are_refused(self):
        for key, value in (("manual_shaping", True), ("manual_bidi", True), ("rescaled", True),
                           ("direction", "ltr"), ("language", "ar")):
            manifest = deepcopy(self.manifest)
            manifest["entries"][0]["metrics"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "logical RTL/Farsi"):
                adapter.validate_logical_entries(manifest, self.catalog)
        manifest = deepcopy(self.manifest)
        manifest["entries"][0]["metrics"]["capabilities"] = {}
        with self.assertRaisesRegex(ValueError, "feature metadata"):
            adapter.validate_logical_entries(manifest, self.catalog)

    def test_outputs_are_isolated_and_previous_ui_roms_protected(self):
        for old in ("private/ootfa-v2-ui.z64", "private/ootfa-v2-ui-raqm.z64"):
            self.assertIn(old, adapter.PROTECTED_ROMS)
            self.assertNotEqual(adapter.ROM, ROOT / old)
        self.assertEqual(adapter.core.TARGET, adapter.TARGET)
        self.assertEqual(adapter.core.RECORD, adapter.RECORD)
        self.assertEqual(adapter.core.ROM, adapter.ROM)
        self.assertEqual(adapter.core.READBACK, adapter.READBACK)
        self.assertIn("reconstructed", adapter.TARGET.name)
        self.assertEqual(adapter.core.sha(adapter.BASE_PATH), adapter.BASE_SHA)

    def test_all_34_reviewed_labels_form_valid_read_only_plan(self):
        digest = adapter.core.sha(self.directory / "manifest.json")
        plan = adapter.installation_plan(self.directory, digest, self.inventory)
        self.assertEqual(len(plan), 34)
        self.assertEqual({row["id"] for row in plan}, set(adapter.ui_font._SIMPLE))
        for row in plan:
            self.assertEqual(row["bytes"], row["width"] * row["height"] * (2 if row["format"] == "ia16" else 1))
        with patch.object(adapter, "TEXTURES", self.directory), patch.object(adapter, "MANIFEST_SHA", digest):
            with patch.object(adapter.core, "run", side_effect=AssertionError("Plan must not build or write a ROM")):
                result = adapter.run("plan")
        self.assertEqual(result["labels"], 34)
        self.assertEqual(result["status"], "validated-plan-no-rom-modified")

    def test_wrong_selected_hash_and_changed_source_provenance_refuse(self):
        with self.assertRaisesRegex(ValueError, "explicit selected"):
            adapter.installation_plan(self.directory, "0" * 64, self.inventory)
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "copy"
            shutil.copytree(self.directory, directory)
            manifest = deepcopy(self.manifest)
            manifest["generator"]["sha256"] = ui_font_raqm.ORIGINAL_GENERATOR_SHA256
            (directory / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "source hashes"):
                adapter.installation_plan(directory, adapter.core.sha(directory / "manifest.json"), self.inventory)

    def test_png_binary_inconsistency_refuses_even_if_supplied_hash_is_updated(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "copy"
            shutil.copytree(self.directory, directory)
            manifest = deepcopy(self.manifest)
            row = manifest["entries"][0]
            path = directory / row["binary"]["path"]
            data = bytearray(path.read_bytes())
            data[0] ^= 1
            path.write_bytes(data)
            row["binary"]["sha256"] = adapter.core.sha(path)
            (directory / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "PNG differs from exported"):
                adapter.installation_plan(directory, adapter.core.sha(directory / "manifest.json"), self.inventory)

    def test_generated_texture_symlinks_and_wrong_identity_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "copy"
            shutil.copytree(self.directory, directory)
            row = self.manifest["entries"][0]
            path = directory / row["png"]["path"]
            path.unlink()
            path.symlink_to(self.directory / row["png"]["path"])
            with self.assertRaisesRegex(ValueError, "linked"):
                adapter.installation_plan(directory, adapter.core.sha(directory / "manifest.json"), self.inventory)
            path.unlink()
            shutil.copyfile(self.directory / row["png"]["path"], path)
            manifest = deepcopy(self.manifest)
            manifest["entries"][0]["id"] = "file_select.controls"
            (directory / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "reviewed RAQM label identities"):
                adapter.installation_plan(directory, adapter.core.sha(directory / "manifest.json"), self.inventory)

    def test_environment_change_and_report_renderer_change_are_refused(self):
        with patch.object(adapter.ui_font_raqm, "require_raqm", return_value={}):
            with self.assertRaisesRegex(ValueError, "environment"):
                adapter.renderer_manifest(self.directory)
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "copy"
            shutil.copytree(self.directory, directory)
            report = json.loads((directory / "fit-report.json").read_text())
            report["renderer"]["manual_bidi"] = True
            (directory / "fit-report.json").write_text(json.dumps(report))
            manifest = deepcopy(self.manifest)
            manifest["fit_report_sha256"] = adapter.core.sha(directory / "fit-report.json")
            (directory / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "identity/renderer"):
                adapter.installation_plan(directory, adapter.core.sha(directory / "manifest.json"), self.inventory)


if __name__ == "__main__":
    unittest.main()
