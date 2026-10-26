"""Validate partial Persian translation drafts while retaining native controls.

Only text segments are supplied by translators. Buttons, dynamic insertions,
message commands, END, and original padding are copied from the source catalog.
Merged translations contain logical Unicode; they are authoring data, not bytes
that can be written directly into the original English ROM text stream.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib
import re
import unicodedata

from .messages import MessageError, encode_message


TRANSLATION_FORMAT = "ootfa-translation-segments-v1"
_ID = re.compile(r"0x[0-9a-fA-F]{4}\Z")
_SHA256 = re.compile(r"[0-9a-fA-F]{64}\Z")


class TranslationError(ValueError):
    """A translation file is structurally invalid or falsely marked completed."""


def _message_id(value: object) -> str:
    if not isinstance(value, str) or _ID.fullmatch(value) is None:
        raise TranslationError("Message id must have the form 0x0001")
    return f"0x{int(value[2:], 16):04X}"


def _catalog_index(catalog: dict) -> dict[str, dict]:
    if not isinstance(catalog, dict) or catalog.get("format") != "ootfa-catalog-v1":
        raise TranslationError("Expected an ootfa-catalog-v1 source catalog")
    if not isinstance(catalog.get("entries"), list):
        raise TranslationError("Source catalog entries must be a list")
    result = {}
    for entry in catalog["entries"]:
        if not isinstance(entry, dict):
            raise TranslationError("Source catalog entries must be objects")
        text_id = _message_id(entry.get("id"))
        if text_id in result:
            raise TranslationError(f"Duplicate source message id {text_id}")
        digest = entry.get("source_sha256")
        if not isinstance(digest, str) or _SHA256.fullmatch(digest) is None:
            raise TranslationError(f"Invalid source hash for {text_id}")
        try:
            source_bytes = encode_message(entry["source_tokens"])
        except (KeyError, MessageError) as error:
            raise TranslationError(f"Invalid source tokens for {text_id}: {error}") from error
        if hashlib.sha256(source_bytes).hexdigest() != digest.lower():
            raise TranslationError(f"Source catalog hash mismatch for {text_id}")
        result[text_id] = entry
    return result


def _internal(entry: dict) -> bool:
    return bool(entry.get("internal")) or _message_id(entry["id"]) in {"0xFFFC", "0xFFFD"}


def _texts(entry: dict) -> list[str]:
    return [token["text"] for token in entry["source_tokens"] if token["type"] == "text"]


def _has_latin_letter(text: str) -> bool:
    return any(unicodedata.category(character).startswith("L")
               and "LATIN" in unicodedata.name(character, "") for character in text)


def _has_persian_or_arabic_letter(text: str) -> bool:
    return any(unicodedata.category(character).startswith("L")
               and "ARABIC" in unicodedata.name(character, "") for character in text)


def _check_text(text_id: str, index: int, source: str, translated: str) -> list[str]:
    for character in translated:
        category = unicodedata.category(character)
        if category == "Cc" or (category == "Cf" and character != "\u200c"):
            raise TranslationError(
                f"{text_id} text segment {index} contains a line break or formatting control; "
                "retain the source control-token skeleton instead"
            )
        if character == "\uFFFD" or 0xFB50 <= ord(character) <= 0xFDFF or 0xFE70 <= ord(character) <= 0xFEFF:
            raise TranslationError(
                f"{text_id} text segment {index} must use intact logical Unicode, not replacement/presentation forms"
            )
    if (_has_latin_letter(source) and _has_latin_letter(translated)
            and not _has_persian_or_arabic_letter(translated)):
        return [f"segment_{index}:english_or_non_persian_placeholder"]
    return []


def _unchanged_english_prose(source: list[str], translated: list[str]) -> bool:
    """Catch obvious copied prose without guessing whether proper names translate."""
    original = " ".join(source).strip()
    replacement = " ".join(translated).strip()
    if original.casefold() != replacement.casefold():
        return False
    words = re.findall(r"[A-Za-z]+", original)
    # Numeric/debug labels and short names remain reviewable instead of being
    # rejected. This is intentionally only an obvious-placeholder heuristic.
    prose_words = {"you", "your", "is", "are", "have", "has", "will", "can",
                   "this", "that", "it", "we", "he", "she", "they", "got", "get"}
    return (len(words) >= 3 and sum(word.islower() for word in words) >= 2
            and any(word.lower() in prose_words for word in words))


def _validated(index: dict[str, dict], translations: dict) -> list[dict]:
    if not isinstance(translations, dict) or translations.get("format") != TRANSLATION_FORMAT:
        raise TranslationError(f"Expected translation format {TRANSLATION_FORMAT}")
    entries = translations.get("entries")
    if not isinstance(entries, list):
        raise TranslationError("Translation entries must be a list")
    seen = set()
    result = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise TranslationError("Each translation entry must be an object")
        text_id = _message_id(entry.get("id"))
        if text_id in seen:
            raise TranslationError(f"Duplicate translation id {text_id}")
        seen.add(text_id)
        if text_id not in index:
            raise TranslationError(f"Unknown translation id {text_id}")
        source_entry = index[text_id]
        if _internal(source_entry):
            raise TranslationError(f"Internal message {text_id} must not be translated")
        digest = entry.get("source_sha256")
        if not isinstance(digest, str) or digest.lower() != source_entry["source_sha256"].lower():
            raise TranslationError(f"Translation source hash mismatch for {text_id}")
        source_texts = _texts(source_entry)
        translated_texts = entry.get("texts")
        if not isinstance(translated_texts, list) or not all(isinstance(text, str) for text in translated_texts):
            raise TranslationError(f"Translation texts for {text_id} must be a list of strings")
        if len(translated_texts) != len(source_texts):
            raise TranslationError(
                f"Text segment count mismatch for {text_id}: "
                f"expected {len(source_texts)}, found {len(translated_texts)}"
            )
        if any(text.strip() for text in source_texts) and not any(text.strip() for text in translated_texts):
            raise TranslationError(f"All translated text is empty for {text_id}")
        status = entry.get("status")
        if not isinstance(status, str) or status not in {"draft", "completed"}:
            raise TranslationError(f"Translation status for {text_id} must be draft or completed")
        issues = []
        for number, (source, translated) in enumerate(zip(source_texts, translated_texts)):
            issues.extend(_check_text(text_id, number, source, translated))
        if status == "completed" and _unchanged_english_prose(source_texts, translated_texts):
            raise TranslationError(
                f"Completed translation {text_id} contains unchanged English prose placeholders; "
                "retain draft status until reviewed"
            )
        result.append({
            "id": text_id,
            "source_sha256": digest.lower(),
            "texts": list(translated_texts),
            "status": status,
            "review_issues": issues,
        })
    return result


def validate_translation_segments(catalog: dict, translations: dict) -> list[dict]:
    """Validate a partial segments file and return normalized draft/completed entries.

    Missing messages are permitted for incremental work but never automatically
    marked translated. Unknown/duplicate ids, source-hash or segment-count
    mismatches, and translations of internal messages are errors. English-only
    replacements carry review flags; unchanged English prose cannot be marked
    completed. Proper names and short/debug labels may remain literal, flagged
    for review. Individual segments may be empty when Persian grammar moves
    their meaning into adjacent segments; the whole message cannot be empty.
    This validates structure and obvious placeholders, not translation quality.
    """
    return _validated(_catalog_index(catalog), translations)


def _stats(index: dict[str, dict], entries: list[dict]) -> dict:
    total = sum(not _internal(entry) for entry in index.values())
    completed = sum(entry["status"] == "completed" for entry in entries)
    draft = sum(entry["status"] == "draft" for entry in entries)
    return {
        "total": total,
        "completed": completed,
        "draft": draft,
        "missing": total - len(entries),
        "internal_excluded": len(index) - total,
        "drafts_with_review_issues": sum(entry["status"] == "draft" and bool(entry["review_issues"])
                                        for entry in entries),
    }


def translation_stats(catalog: dict, translations: dict) -> dict:
    """Return explicit completed/draft/missing counts, excluding internal entries."""
    index = _catalog_index(catalog)
    return _stats(index, _validated(index, translations))


def merge_translations(catalog: dict, translations: dict) -> dict:
    """Return a source-preserving catalog with logical Persian translation tokens.

    Each replacement is applied only to a source ``text`` token. Every other
    token is deep-copied verbatim. This deliberately does not call the native
    encoder on Persian. The result remains authoring data, with missing and
    draft messages clearly distinguished from explicitly completed ones.
    Existing translation fields are regenerated from this complete input file;
    callers combining multiple batches should concatenate their entries first.
    """
    index = _catalog_index(catalog)
    validated = _validated(index, translations)
    translated_by_id = {entry["id"]: entry for entry in validated}
    result = deepcopy(catalog)
    for entry in result["entries"]:
        text_id = _message_id(entry["id"])
        entry["translation_tokens"] = None
        entry["status"] = "untranslated"
        entry.pop("review_issues", None)
        if text_id not in translated_by_id:
            continue
        translated = translated_by_id[text_id]
        tokens = deepcopy(entry["source_tokens"])
        replacements = iter(translated["texts"])
        for token in tokens:
            if token["type"] == "text":
                token["text"] = next(replacements)
        entry["translation_tokens"] = tokens
        entry["status"] = translated["status"]
        if translated["review_issues"]:
            entry["review_issues"] = list(translated["review_issues"])
    stats = _stats(index, validated)
    result["translation_stats"] = stats
    result["status"] = "completed" if stats["total"] > 0 and stats["completed"] == stats["total"] else "incomplete"
    return result


def slice_source(catalog: dict, start: int = 0, limit: int = 100) -> dict:
    """Return a private source batch with ordered text fragments and token context.

    Offsets count non-internal messages. Extracted game dialogue belongs only
    in the ignored ``private/`` directory, never in committed/public fixtures.
    Batches are source excerpts, not translation files; their original English
    texts must not be silently accepted as completed Persian translations.
    """
    index = _catalog_index(catalog)
    if isinstance(start, bool) or not isinstance(start, int) or start < 0:
        raise TranslationError("Batch start must be a nonnegative integer")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
        raise TranslationError("Batch limit must be between 1 and 1000")
    eligible = [entry for entry in index.values() if not _internal(entry)]
    entries = []
    for entry in eligible[start:start + limit]:
        entries.append({
            "id": _message_id(entry["id"]),
            "source_sha256": entry["source_sha256"],
            "box_type": entry["box_type"],
            "box_position": entry["box_position"],
            "texts": _texts(entry),
            "source_tokens": deepcopy(entry["source_tokens"]),
        })
    return {
        "format": "ootfa-translation-source-v1",
        "target_language": "fa-IR",
        "start": start,
        "total": len(eligible),
        "entries": entries,
    }
