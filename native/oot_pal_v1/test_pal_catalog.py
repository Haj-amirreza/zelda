from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from ootfa.messages import encode_message, export_catalog
from ootfa.rom import DmaEntry
from pal_catalog import ROOT, TREE, bind_draft, extract, segment, slot_skeleton, table_bytes
from source_proposal import describe_hooks


def message(identifier, tokens):
    return export_catalog([{"id": identifier, "box_type": 0, "box_position": 0,
                            "data_hex": encode_message(tokens).hex()}])["entries"][0]


class RegionalBindingTests(unittest.TestCase):
    def setUp(self):
        self.tokens = [{"type": "text", "text": "Alpha"}, {"type": "control", "name": "COLOR", "args_hex": "42"},
                       {"type": "text", "text": "Beta"}, {"type": "control", "name": "END"},
                       {"type": "padding", "data_hex": "00"}]
        self.us = message("0x0001", self.tokens)
        other = deepcopy(self.tokens)
        other[0]["text"] = "Regional wording"
        other[-1]["data_hex"] = "000000"
        self.pal = message("0x0001", other)
        self.draft = {"id": "0x0001", "source_sha256": self.us["source_sha256"],
                      "texts": ["نمونه", "متن"], "status": "draft"}

    def test_regional_padding_and_words_keep_PAL_source_and_provenance(self):
        before = deepcopy(self.pal)
        bound, reasons = bind_draft(self.pal, self.us, self.draft)
        self.assertEqual(reasons, [])
        self.assertEqual(bound["source_sha256"], self.pal["source_sha256"])
        self.assertEqual(bound["regional_binding"]["original_US_source_sha256"], self.us["source_sha256"])
        self.assertTrue(bound["regional_binding"]["source_text_changed"])
        self.assertEqual(bound["regional_binding"]["source_review"], "required")
        self.assertEqual(self.pal, before)

    def test_one_changed_control_operand_is_a_hard_refusal(self):
        tokens = deepcopy(self.tokens)
        tokens[1]["args_hex"] = "43"
        pal = message("0x0001", tokens)
        result, reasons = bind_draft(pal, self.us, self.draft)
        self.assertIsNone(result)
        self.assertIn("nontext-control-skeleton-differs", reasons)

    def test_fragment_mismatch_and_changed_text_slot_are_refused(self):
        tokens = [deepcopy(self.tokens[1]), deepcopy(self.tokens[0]), deepcopy(self.tokens[3])]
        pal = message("0x0001", tokens)
        result, reasons = bind_draft(pal, self.us, self.draft)
        self.assertIsNone(result)
        self.assertIn("text-fragment-count-differs", reasons)
        us = message("0x0002", [{"type": "text", "text": "One"}, self.tokens[1], self.tokens[3]])
        pal = message("0x0002", [self.tokens[1], {"type": "text", "text": "One"}, self.tokens[3]])
        draft = {"id": "0x0002", "source_sha256": us["source_sha256"], "texts": ["یک"], "status": "draft"}
        self.assertEqual(bind_draft(pal, us, draft)[1], ["text-slot-placement-differs"])

    def test_cross_ID_or_unproven_source_hash_cannot_be_bound(self):
        with self.assertRaises(ValueError):
            bind_draft(dict(self.pal, id="0x0002"), self.us, self.draft)
        changed = deepcopy(self.pal)
        changed["source_tokens"][0]["text"] = "tampered"
        with self.assertRaises(ValueError):
            bind_draft(changed, self.us, self.draft)

    def test_DMA_segments_are_resolved_by_regional_symbols_not_US_indices(self):
        rom = b"prefix" + b"region"
        entry = DmaEntry(0x1000, 0x1006, 6, 0)
        linker = " 0x00001000 _nes_font_staticSegmentRomStart = LOADADDR (..x)\n 0x00001006 _nes_font_staticSegmentRomEnd = .\n"
        data, metadata = segment(rom, [DmaEntry(0, 0, 0, 0), entry], linker, "nes_font_static")
        self.assertEqual(data, b"region")
        self.assertEqual(metadata["dma_index"], 1)
        with self.assertRaises(ValueError):
            segment(rom, [entry, entry], linker, "nes_font_static")

    def test_raw_table_retains_reserved_byte_and_complete_sentinel(self):
        table = struct.pack(">HBBI", 1, 0x23, 0xAB, 0x07000000) + struct.pack(">HBBI", 0xFFFF, 0, 0xCD, 0x07000002)
        self.assertEqual(table_bytes(b"pad!" + table, 4), table)
        with self.assertRaises(ValueError):
            table_bytes(table[:-1], 0)


class ActualPALFoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ROOT / "private/base-pal-11.z64").exists() or not TREE.exists():
            raise unittest.SkipTest("Private matched PAL baseline unavailable")
        cls.catalog, cls.profile, cls.metrics, cls.raw = extract(TREE, (ROOT / "private/base-pal-11.z64").read_bytes())

    def test_complete_actual_PAL_bank_roundtrip_and_regional_geometry(self):
        self.assertEqual(len(self.catalog["entries"]), 2116)
        self.assertEqual(sum(not e["internal"] for e in self.catalog["entries"]), 2114)
        self.assertEqual(self.profile["dma_table_offset"], 0x7950)
        self.assertEqual(self.profile["language"], {"ENG": 0, "GER": 1, "FRA": 2})
        self.assertEqual(self.profile["tv_hz"], 50)
        for language in ("GER", "FRA"):
            self.assertEqual(self.profile["other_language_pointer_tables"][language]["entry_bytes"], 4)
            self.assertEqual(self.profile["other_language_pointer_tables"][language]["policy"], "preserve-original")
        self.assertEqual(self.profile["stock_font"]["cells"], 139)
        self.assertEqual(len(self.metrics["ascii"]), 95)
        self.assertTrue(all(encode_message(e["source_tokens"]) for e in self.catalog["entries"]))

    def test_published_profile_matches_the_actual_regional_baseline(self):
        published = json.loads((Path(__file__).parent / "profile-pal11-eu.json").read_text())
        self.assertEqual(published, self.profile)

    def test_PAL_specific_source_hook_and_three_language_gate_C99(self):
        source = (TREE / "src/code/z_message.c").read_text()
        proposal = describe_hooks(source, self.profile["source_hashes"]["src/code/z_message.c"])
        self.assertEqual(proposal["lookup_function"], "Message_FindMessagePAL")
        self.assertFalse(proposal["implemented"])
        cc = shutil.which("cc")
        self.assertIsNotNone(cc)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            code = '#include <assert.h>\n#include "ootfa_pal_v1_contract.h"\nint main(void) {\n'
            code += 'assert(OotfaPalV1_ShouldUsePersian(0,0,1));\n'
            code += 'assert(!OotfaPalV1_ShouldUsePersian(1,0,1));\nassert(!OotfaPalV1_ShouldUsePersian(2,0,1));\n'
            code += 'assert(!OotfaPalV1_ShouldUsePersian(0,1,1));\nassert(!OotfaPalV1_ShouldUsePersian(0,0,0));\n'
            code += 'assert(!OotfaPalV1_ShouldUsePersian(-1,0,1));\nassert(!OotfaPalV1_ShouldUsePersian(0,0,2));\nreturn 0; }\n'
            (path / "contract.c").write_text(code)
            subprocess.run([cc, "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic", "-I", str(Path(__file__).parent),
                            str(path / "contract.c"), "-o", str(path / "contract")], check=True, capture_output=True)
            subprocess.run([str(path / "contract")], check=True)


if __name__ == "__main__":
    unittest.main()
