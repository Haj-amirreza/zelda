"""Synthetic authoring inputs; no game dialogue or assets."""

from copy import deepcopy
import unittest

from ootfa.messages import export_catalog
from ootfa.translation import (
    TRANSLATION_FORMAT, TranslationError, merge_translations, slice_source,
    translation_stats, validate_translation_segments,
)


def source_catalog():
    return export_catalog([
        {"id": "0x0001", "box_type": 0, "box_position": 3,
         "data_hex": b"Hello \x0f\x05\x40 world\x9f\x01!\x02\0\0".hex()},
        {"id": "0x0002", "box_type": 2, "box_position": 1,
         "data_hex": b"Number 123\x02".hex()},
        {"id": "0xFFFD", "box_type": 0, "box_position": 0, "data_hex": "02"},
    ])


def translation(catalog, texts=None, status="draft"):
    return {"format": TRANSLATION_FORMAT, "entries": [{
        "id": "0x0001", "source_sha256": catalog["entries"][0]["source_sha256"],
        "texts": ["سلام ", " دنیا", "!"] if texts is None else texts,
        "status": status,
    }]}


class TranslationTests(unittest.TestCase):
    def test_merge_preserves_all_nontext_tokens_and_source(self):
        catalog = source_catalog()
        untouched = deepcopy(catalog)
        merged = merge_translations(catalog, translation(catalog))
        original_entry = catalog["entries"][0]
        merged_entry = merged["entries"][0]
        self.assertEqual(catalog, untouched)
        self.assertEqual(merged_entry["source_tokens"], original_entry["source_tokens"])
        self.assertEqual(
            [token for token in merged_entry["translation_tokens"] if token["type"] != "text"],
            [token for token in original_entry["source_tokens"] if token["type"] != "text"],
        )
        self.assertEqual([token["text"] for token in merged_entry["translation_tokens"] if token["type"] == "text"],
                         ["سلام ", " دنیا", "!"])
        self.assertEqual(merged_entry["status"], "draft")
        self.assertIsNone(merged["entries"][1]["translation_tokens"])
        self.assertEqual(merged["status"], "incomplete")

    def test_stats_distinguish_draft_completed_missing_internal(self):
        catalog = source_catalog()
        self.assertEqual(translation_stats(catalog, translation(catalog)), {
            "total": 2, "completed": 0, "draft": 1, "missing": 1,
            "internal_excluded": 1, "drafts_with_review_issues": 0,
        })
        data = translation(catalog, status="completed")
        data["entries"].append({"id": "0x0002", "source_sha256": catalog["entries"][1]["source_sha256"],
                                "texts": ["شماره ۱۲۳"], "status": "completed"})
        self.assertEqual(merge_translations(catalog, data)["status"], "completed")

    def test_duplicate_unknown_internal_hash_and_counts_rejected(self):
        catalog = source_catalog()
        original = translation(catalog)
        invalid = []
        duplicate = deepcopy(original); duplicate["entries"] *= 2; invalid.append(duplicate)
        for field, value in (("id", "0xFFFF"), ("source_sha256", "0" * 64),
                             ("texts", ["سلام"]), ("texts", ["سلام", None, "!"]),
                             ("status", "translated")):
            changed = deepcopy(original); changed["entries"][0][field] = value; invalid.append(changed)
        internal = deepcopy(original)
        internal["entries"][0].update(id="0xFFFD", source_sha256=catalog["entries"][2]["source_sha256"], texts=[])
        invalid.append(internal)
        for data in invalid:
            with self.subTest(data=data), self.assertRaises(TranslationError):
                validate_translation_segments(catalog, data)

    def test_source_modification_and_stale_hash_rejected(self):
        catalog = source_catalog(); data = translation(catalog)
        catalog["entries"][0]["source_tokens"][0]["text"] = "Tampered"
        with self.assertRaisesRegex(TranslationError, "Source catalog hash mismatch"):
            merge_translations(catalog, data)

    def test_english_placeholders_remain_flagged_drafts(self):
        catalog = source_catalog()
        data = translation(catalog, texts=["Hello ", " world", "!"])
        merged = merge_translations(catalog, data)
        self.assertEqual(merged["translation_stats"]["drafts_with_review_issues"], 1)
        self.assertTrue(merged["entries"][0]["review_issues"])
        # A short label/name remains an explicit review issue, not an inferred
        # translation failure. Unchanged complete English prose is rejected.
        data["entries"][0]["status"] = "completed"
        self.assertTrue(merge_translations(catalog, data)["entries"][0]["review_issues"])
        catalog = export_catalog([{"id": "0x0001", "box_type": 0, "box_position": 0,
                                  "data_hex": b"You got a synthetic object!\x02".hex()}])
        data = translation(catalog, texts=["You got a synthetic object!"], status="completed")
        with self.assertRaisesRegex(TranslationError, "placeholders"):
            merge_translations(catalog, data)

    def test_rejects_empty_controls_and_presentation_forms(self):
        catalog = source_catalog()
        for text in ("سلام\n", "سلام\u202e", "\uFE8D", "\uFFFD"):
            with self.subTest(text=text), self.assertRaises(TranslationError):
                validate_translation_segments(catalog, translation(catalog, texts=[text, "دنیا", "!"]))
        self.assertEqual(len(validate_translation_segments(
            catalog, translation(catalog, texts=["می\u200cروم", "دنیا", "!"]))), 1)
        # Empty segments permit moving Persian sentence grammar across color
        # or insert boundaries without changing the token skeleton.
        self.assertEqual(len(validate_translation_segments(
            catalog, translation(catalog, texts=["", "دنیا", " را دیدی!"]))), 1)
        with self.assertRaisesRegex(TranslationError, "All translated text is empty"):
            validate_translation_segments(catalog, translation(catalog, texts=["", " ", ""]))

    def test_slices_are_source_only_and_exclude_internal(self):
        catalog = source_catalog()
        batch = slice_source(catalog, 1, 100)
        self.assertEqual(batch["format"], "ootfa-translation-source-v1")
        self.assertEqual(batch["total"], 2)
        self.assertEqual([entry["id"] for entry in batch["entries"]], ["0x0002"])
        self.assertEqual(batch["entries"][0]["texts"], ["Number 123"])
        self.assertEqual(slice_source(catalog, 10, 1)["entries"], [])
        with self.assertRaises(TranslationError):
            slice_source(catalog, -1)
        with self.assertRaises(TranslationError):
            slice_source(catalog, limit=0)

    def test_empty_translation_never_claims_completion(self):
        catalog = source_catalog()
        data = {"format": TRANSLATION_FORMAT, "entries": []}
        merged = merge_translations(catalog, data)
        self.assertEqual(merged["status"], "incomplete")
        self.assertEqual(merged["translation_stats"]["missing"], 2)


if __name__ == "__main__":
    unittest.main()
