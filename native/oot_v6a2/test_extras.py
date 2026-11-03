"""Focused frozen-input, installation and exact-section readback checks."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import tempfile
import unittest
from unittest import mock

from ootfa.rom import DmaEntry, FONT_DMA_INDEX, extract_dma_file, read_dma_table

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPEC = importlib.util.spec_from_file_location("ootfa_v6a2_extras_tested", HERE / "extras.py")
extras = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(extras)
SOURCE = ROOT / "private/builds/restored-20261030/zelda-oot-reference"


class ExtrasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui, cls.title, cls.name, _ = extras.validate_inputs(SOURCE)
        cls.ui_plan = cls.ui.installation_plan(extras.UI_DIRECTORY, extras.UI_MANIFEST_SHA, SOURCE)
        cls.temporary = tempfile.TemporaryDirectory(prefix="oot-v6a2-extras-tests-", dir=ROOT / "private/builds")
        cls.target = Path(cls.temporary.name) / "oot-v6a2-independent-target"
        cls.target.mkdir()
        paths = {row[key] for row in cls.ui_plan for key in ("pngpath", "xml_path", "source_c")}
        paths.update(cls.name.SOURCE_HASHES)
        paths.update(cls.title.SOURCE_HASHES)
        paths.add(str(extras.FONT_SOURCE))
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
        self.assertEqual(len(extras.verify_installed_names(self.target)), 13)
        hooks = json.loads((self.output / "name-hooks/manifest.json").read_text())
        self.assertEqual(hooks, json.loads(extras.NAME_HOOKS_REFERENCE.read_text()))
        self.assertFalse(self.stale_ui.exists())
        self.assertEqual(self.message.read_text(), "root-owned transformed message source\n")
        self.assertEqual(self.retained.read_text(), "root-owned existing34 UI\n")
        self.assertEqual(self.plan["exact_elf_segments"], ["ovl_file_choose", "ovl_En_Mag", "code"])
        self.assertEqual(len(self.plan["asset_segments"]), 66)  #64UI + title object + ROM font.
        self.assertFalse((self.target / "src/code/ootfa_name/atlas.inc").exists())
        self.assertTrue((self.target / "src/code/ootfa_name/metadata.inc").exists())
        self.assertEqual(self.plan["font_install"]["atlas_offset"], 0x4580)
        self.assertEqual(self.plan["font_install"]["expected_bank_bytes"], 41856)

    def test_frozen_inputs_cover_every_copy_and_reject_changed_source(self):
        extras.check_frozen_inputs(self.plan)
        for row in self.plan["copied_files"]:
            self.assertEqual(self.plan["frozen_inputs"][row["source"]], row["sha256"])
            self.assertEqual(self.plan["frozen_inputs"][row["target"]], row["sha256"])
        for relative in ("src/code/ootfa_name/core.inc", "src/code/ootfa_name/metadata.inc",
                         str(extras.FONT_SOURCE), str(extras.FONT_SOURCE.parent / "ootfa_name_font_append.inc")):
            with self.subTest(relative=relative):
                file = self.target / relative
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
        self.assertEqual(extras.atlas_occurrences(b"12345678" + atlas, atlas, 1), [8])
        self.assertEqual(extras.atlas_occurrences(b"maincode-without-pixels", atlas, 0), [])
        with self.assertRaisesRegex(ValueError, "count/alignment"):
            extras.atlas_occurrences(b"X" + atlas, atlas, 1)
        with self.assertRaisesRegex(ValueError, "count/alignment"):
            extras.atlas_occurrences(atlas, atlas, 2)
        with self.assertRaisesRegex(ValueError, "count/alignment"):
            extras.atlas_occurrences(atlas, atlas, 0)

    def test_lazy_font_exact_prefix_tail_physical_bytes_and_uncompressed_required(self):
        base = (ROOT / "private/base-us-10.z64").read_bytes()
        prefix = extract_dma_file(base, read_dma_table(base)[FONT_DMA_INDEX])
        atlas = (extras.NAME_DIRECTORY / "atlas.i4").read_bytes()
        bank = prefix + atlas
        rom = b"\0" * 32 + bank
        entry = DmaEntry(0x100000, 0x100000 + len(bank), 32, 0)
        report = extras.verify_font_dma(rom, entry, prefix, prefix, atlas)
        self.assertTrue(report["physical_and_extracted_bytes_identical"])
        self.assertTrue(report["all188_cells_byte_exact"])
        self.assertEqual(report["atlas_offset"], 0x4580)
        for position in (32, 32 + extras.FONT_PREFIX_BYTES, len(rom) - 1):
            with self.subTest(position=position):
                changed = bytearray(rom)
                changed[position] ^= 1
                with self.assertRaisesRegex(ValueError, "physical prefix/tail"):
                    extras.verify_font_dma(bytes(changed), entry, prefix, prefix, atlas)
        with self.assertRaisesRegex(ValueError, "uncompressed"):
            extras.verify_font_dma(rom, DmaEntry(entry.vrom_start, entry.vrom_end, 32, len(rom)), prefix, prefix, atlas)
        with self.assertRaisesRegex(ValueError, "prefix or appended"):
            extras.verify_font_dma(rom, entry, prefix, b"X" + prefix[1:], atlas)
        with self.assertRaisesRegex(ValueError, "uncompressed"):
            extras.verify_font_dma(rom, DmaEntry(entry.vrom_start, entry.vrom_end + 640, 32, 0), prefix, prefix, atlas)

    def test_lazy_font_plan_source_and_offset_changes_refused(self):
        extras.validate_font_plan(self.plan["font_install"])
        for key, replacement in (("atlas_offset", 0x4800), ("new_zero_padding_bytes", 640),
                                 ("required_final_font_uncompressed", False), ("font_dma_index", 22),
                                 ("patched_source_sha256", "0" * 64)):
            with self.subTest(key=key):
                changed = deepcopy(self.plan["font_install"])
                changed[key] = replacement
                with self.assertRaisesRegex(ValueError, "prefix/tail/range"):
                    extras.validate_font_plan(changed)

    def test_fontless_title_header_and_generated_source_are_frozen(self):
        manifest = json.loads((extras.TITLE_DIRECTORY / "manifest.json").read_text())
        extras.verify_installed_title_sources(self.target, self.title, manifest)
        self.assertEqual(manifest["memory"]["new_sizeof_EnMag"], 400)
        for relative in (self.title.ACTOR, self.title.HEADER):
            file = self.target / relative
            original = file.read_bytes()
            try:
                file.write_bytes(original + b"\n")
                with self.assertRaisesRegex(ValueError, "hash differs"):
                    extras.check_frozen_inputs(self.plan)
                with self.assertRaisesRegex(ValueError, "hash differs"):
                    extras.verify_installed_title_sources(self.target, self.title, manifest)
            finally:
                file.write_bytes(original)

    def test_profile400_is_read_from_unique_bounded_elf_symbol_offset(self):
        reader = mock.Mock()
        reader.sections = [(0, 2, 0, 0, 0x1000, 16, 0, 0, 0, 16)]
        reader.by_name = {"..ovl_En_Mag": (0, 1, 7, 0x80001000, 0, 0x100, 0, 0, 16, 0)}
        reader.symbol.return_value = ("En_Mag_Profile", 0x80001020, ("En_Mag_Profile", 17, 0, "..ovl_En_Mag"))
        reader.read.return_value = struct.pack(">IIIBBH", 0, 0x80001020, 0x20, 17, 0, 0)
        offset = extras.title_profile_offset(reader)
        self.assertEqual(offset, 0x20)
        payload = bytearray(0x100)
        # Pinned retail actor id/category/flags/object prefix is unchanged.
        payload[offset:offset+12] = bytes.fromhex("0171060000000030014a0000")
        struct.pack_into(">I", payload, offset+0x0C, 400)
        old_reader = mock.Mock()
        old_reader.sections, old_reader.by_name = reader.sections, reader.by_name
        old_reader.symbol.return_value = reader.symbol.return_value
        old_reader.read.return_value = reader.read.return_value
        old_reader.data.return_value = bytes(payload)
        self.assertEqual(extras.verify_title_profile(reader, old_reader, bytes(payload), self.title)["instanceSize"], 400)
        for wrong_size in (0x1A0, 0xE318):
            struct.pack_into(">I", payload, offset+0x0C, wrong_size)
            with self.assertRaisesRegex(ValueError, "instanceSize"):
                self.title.verify_profile_payload(bytes(payload), offset)
        struct.pack_into(">I", payload, offset+0x0C, 400)
        payload[offset] ^= 1
        with self.assertRaises(ValueError):
            extras.verify_title_profile(reader, old_reader, bytes(payload), self.title)
        reader.symbol.return_value = ("En_Mag_Profile", 0x800010F0, ("En_Mag_Profile", 17, 0, "..ovl_En_Mag"))
        with self.assertRaisesRegex(ValueError, "range differs"):
            extras.title_profile_offset(reader)


if __name__ == "__main__":
    unittest.main()
