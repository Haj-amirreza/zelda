"""Focused frozen-input, installation and exact-section readback checks."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPEC = importlib.util.spec_from_file_location("ootfa_v6_extras_tested", HERE / "extras.py")
extras = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(extras)
SOURCE = ROOT / "private/builds/restored-20261030/zelda-oot-reference"


class ExtrasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui, cls.title, cls.name, _ = extras.validate_inputs(SOURCE)
        cls.ui_plan = cls.ui.installation_plan(extras.UI_DIRECTORY, extras.UI_MANIFEST_SHA, SOURCE)
        cls.temporary = tempfile.TemporaryDirectory(prefix="oot-v6-extras-tests-", dir=ROOT / "private/builds")
        cls.target = Path(cls.temporary.name) / "independent-target"
        cls.target.mkdir()
        paths = {row[key] for row in cls.ui_plan for key in ("pngpath", "xml_path", "source_c")}
        paths.update(cls.name.SOURCE_HASHES)
        paths.update(cls.title.SOURCE_HASHES)
        paths.update({"tools/assets/n64texconv/__init__.py", "tools/assets/n64texconv/libn64texconv.so"})
        for relative in paths:
            target = cls.target / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / relative, target)
        cls.message = cls.target / "src/code/z_message.c"
        cls.message.parent.mkdir(parents=True, exist_ok=True)
        cls.message.write_text("root-owned transformed message source\n")
        cls.retained = cls.target / "extracted/ntsc-1.0/assets/textures/title_static/retained34.txt"
        cls.retained.parent.mkdir(parents=True, exist_ok=True)
        cls.retained.write_text("root-owned existing34 UI\n")
        cls.stale_ui = cls.target / cls.ui_plan[0]["target_inc"]
        cls.stale_ui.parent.mkdir(parents=True, exist_ok=True)
        cls.stale_ui.write_text("stale converter result")
        cls.output = Path(cls.temporary.name) / "generated-extras"
        cls.plan = extras.install_all(SOURCE, cls.target, cls.output)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_install_every_reviewed_asset_and_fresh_current_name_hooks(self):
        self.assertEqual(len(self.plan["ui_plan"]), 286)
        self.assertEqual(len({row["id"] for row in self.plan["ui_plan"]}), 284)
        self.assertEqual(len(extras.verify_installed_names(self.target)), 10)
        hooks = json.loads((self.output / "name-hooks/manifest.json").read_text())
        self.assertEqual(hooks, json.loads(extras.NAME_HOOKS_REFERENCE.read_text()))
        self.assertFalse(self.stale_ui.exists())
        self.assertEqual(self.message.read_text(), "root-owned transformed message source\n")
        self.assertEqual(self.retained.read_text(), "root-owned existing34 UI\n")
        self.assertEqual(self.plan["exact_elf_segments"], ["ovl_file_choose", "ovl_En_Mag", "code"])
        self.assertEqual(len(self.plan["asset_segments"]), 65)  #64UI DMA files + title object.

    def test_frozen_inputs_cover_every_copy_and_reject_changed_source(self):
        extras.check_frozen_inputs(self.plan)
        for row in self.plan["copied_files"]:
            self.assertEqual(self.plan["frozen_inputs"][row["source"]], row["sha256"])
            self.assertEqual(self.plan["frozen_inputs"][row["target"]], row["sha256"])
        file = self.target / "src/code/ootfa_name/core.inc"
        original = file.read_bytes()
        try:
            file.write_bytes(original + b"\n")
            with self.assertRaisesRegex(ValueError, "hash differs"):
                extras.check_frozen_inputs(self.plan)
            with self.assertRaisesRegex(ValueError, "hash differs"):
                extras.verify_installed_names(self.target)
        finally:
            file.write_bytes(original)

    def test_changed_manifest_checkpoint_refused_before_output_or_mutation(self):
        with mock.patch.object(extras, "UI_MANIFEST_SHA", "0" * 64):
            with self.assertRaisesRegex(ValueError, "hash differs"):
                extras.validate_inputs(SOURCE)
        with self.assertRaisesRegex(ValueError, "fresh private"):
            extras.install_all(SOURCE, SOURCE, self.output)

    def test_changed_ui_range_hash_and_destination_refused(self):
        extras.validate_ui_plan(self.ui_plan)
        for key, replacement in (("offset", self.ui_plan[0]["offset"] + 1), ("bytes", 1),
                                 ("width", 47), ("binary_sha256", "0" * 64),
                                 ("target_inc", "../../unexpected")):
            with self.subTest(key=key):
                changed = deepcopy(self.ui_plan)
                changed[0][key] = replacement
                with self.assertRaisesRegex(ValueError, "differs"):
                    extras.validate_ui_plan(changed)

    def test_exact_and_unselected_ui_bytes_are_both_required(self):
        row = self.ui_plan[0]
        size = row["offset"] + row["bytes"] + 8
        old = bytes(size)
        new = bytearray(old)
        binary = Path(row["binary_path"]).read_bytes()
        new[row["offset"]:row["offset"] + row["bytes"]] = binary
        asset = row["asset_file"]
        self.ui.verify_segments({asset: bytes(new)}, {asset: old}, [row])
        new[0] ^= 1
        with self.assertRaisesRegex(ValueError, "Unselected bytes"):
            self.ui.verify_segments({asset: bytes(new)}, {asset: old}, [row])
        new[0] ^= 1
        new[row["offset"]] ^= 1
        with self.assertRaisesRegex(ValueError, "Actual ROM UI"):
            self.ui.verify_segments({asset: bytes(new)}, {asset: old}, [row])

    def test_entire_emitted_changed_section_required_not_just_atlas_or_prompt(self):
        reader = mock.Mock()
        reader.by_name = {"..ovl_file_choose": (0, 1), "..ovl_En_Mag": (0, 1), "..code": (0, 1)}
        payload = b"instructions" + bytes(range(64)) + b"outside-textures"
        reader.data.return_value = payload
        for segment in ("ovl_file_choose", "ovl_En_Mag", "code"):
            with self.subTest(segment=segment):
                proof = extras.require_exact_section(reader, segment, payload)
                self.assertEqual(proof["entire_emitted_section"], "passed")
                with self.assertRaisesRegex(ValueError, "Entire new ELF section"):
                    extras.require_exact_section(reader, segment, b"X" + payload[1:])
                with self.assertRaisesRegex(ValueError, "Entire new ELF section"):
                    extras.require_exact_section(reader, segment, payload + b"\0")

    def test_dma_segment_mapping_rejects_missing_ambiguous_or_nonconcrete(self):
        entry = mock.Mock(vrom_start=0x1230, is_syms=False)
        linker = "0x00001230 _ovl_file_chooseSegmentRomStart = LOADADDR (..ovl_file_choose)\n"
        self.assertEqual(extras.dma_index(linker, [entry], "ovl_file_choose"), 0)
        with self.assertRaisesRegex(ValueError, "one concrete"):
            extras.dma_index(linker, [entry, entry], "ovl_file_choose")
        with self.assertRaisesRegex(ValueError, "unique linker"):
            extras.dma_index(linker + "0x9999 _ovl_file_chooseSegmentRomStart\n", [entry], "ovl_file_choose")
        with self.assertRaisesRegex(ValueError, "one concrete"):
            extras.dma_index(linker, [mock.Mock(vrom_start=0x1230, is_syms=True)], "ovl_file_choose")

    def test_name_atlas_exact_occurrences_and_alignment_required(self):
        atlas = b"abcdefgh"
        self.assertEqual(extras.atlas_occurrences(atlas + b"12345678" + atlas, atlas, 2), [0, 16])
        with self.assertRaisesRegex(ValueError, "count/alignment"):
            extras.atlas_occurrences(b"X" + atlas, atlas, 1)
        with self.assertRaisesRegex(ValueError, "count/alignment"):
            extras.atlas_occurrences(atlas, atlas, 2)


if __name__ == "__main__":
    unittest.main()
