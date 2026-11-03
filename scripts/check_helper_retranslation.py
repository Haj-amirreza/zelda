#!/usr/bin/env python3
"""Check staged helper-based rewrites without changing the installed drafts/ROM.

This checks provenance and structure. Meaning, voice and in-game fit remain
separate review gates; passing this command never marks a translation complete.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / 'translation-policy/helper-cb61ded3'
STAGED = ROOT / 'translations/helper-retranslation-20261103'
FORMAT = 'ootfa-translation-segments-v1'
sys.path.insert(0, str(ROOT / 'src'))
from ootfa.translation import validate_translation_segments


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def describe(path):
    return {'path': str(path.relative_to(ROOT)),
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'bytes': path.stat().st_size}


def inspect():
    reference = read(POLICY / 'manifest.json')
    for row in reference['files']:
        path = POLICY / row['path']
        actual = describe(path)
        if actual['sha256'] != row['sha256'] or actual['bytes'] != row['bytes']:
            raise ValueError('Changed helper reference: ' + row['path'])
    baseline, baseline_files = {}, []
    for path in sorted((ROOT / 'translations/fa').glob('*.json')):
        doc = read(path)
        if doc.get('format') != FORMAT:
            continue
        baseline_files.append(describe(path))
        for entry in doc['entries']:
            if entry['id'] in baseline:
                raise ValueError('Duplicate installed ID: ' + entry['id'])
            baseline[entry['id']] = entry
    if len(baseline) != 2114:
        raise ValueError('Unexpected installed draft inventory; review before changing the queue')
    staged, batches = {}, []
    for path in sorted(STAGED.glob('*.json')):
        doc = read(path)
        if doc.get('format') != FORMAT:
            continue
        for entry in doc['entries']:
            text_id = entry['id']
            if text_id in staged or text_id not in baseline:
                raise ValueError('Duplicate/unknown staged ID: ' + text_id)
            original = baseline[text_id]
            if entry['source_sha256'] != original['source_sha256']:
                raise ValueError('Changed source hash: ' + text_id)
            texts = entry.get('texts')
            if not isinstance(texts, list) or not all(isinstance(t, str) for t in texts):
                raise ValueError('Expected logical Unicode fragments: ' + text_id)
            if len(texts) != len(original['texts']) or entry.get('status') != 'draft':
                raise ValueError('Changed segment count or false completion: ' + text_id)
            staged[text_id] = entry
        batches.append({**describe(path), 'messages': len(doc['entries'])})
    combined = {'format': FORMAT, 'entries': list(staged.values())}
    catalog = ROOT / 'private/messages-catalog.json'
    if catalog.exists():
        validate_translation_segments(read(catalog), combined)
    return {
        'format': 'ootfa-helper-retranslation-progress-v1',
        'source_repository': reference['source_repository'],
        'source_head': reference['source_head'],
        'policy_manifest': describe(POLICY / 'manifest.json'),
        'policy_source_files_hash_verified': len(reference['files']),
        'baseline_files': baseline_files,
        'target_dialogue_messages': len(baseline),
        'newly_retranslated_drafts': len(staged),
        'changed_from_installed_draft': sum(e['texts'] != baseline[i]['texts'] for i, e in staged.items()),
        'completed_message_ids': sorted(staged, key=lambda x: int(x, 16)),
        'remaining_message_ids': sorted(set(baseline) - set(staged), key=lambda x: int(x, 16)),
        'batches': batches,
        'original_catalog_structure_checked': catalog.exists(),
        'review_sidecars': [describe(p) for p in sorted(STAGED.glob('*.review.json'))],
        'independent_qa_sidecars': [describe(p) for p in sorted(STAGED.glob('*.qa.json'))],
        'qa_resolutions': [describe(p) for p in sorted(STAGED.glob('*.resolutions.json'))],
        'ui_label_retranslation': 'not-started;356 legacy labels require separate review',
        'new_drafts_installed_in_rom': False,
        'human_language_approval': False,
        'new_corpus_font_fit': 'not-run',
        'in_game_validated': False,
        'pending_glossary_topics': reference['glossary']['current_pending_topics'],
        'next_action': 'Review staged meanings/voices, continue remaining IDs in20..40message batches, then a new full-corpus fit/build; never reuse the frozen a2 snapshot after draft changes.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-progress', action='store_true')
    args = parser.parse_args()
    report = inspect()
    progress = STAGED / 'progress.json'
    if args.write_progress:
        STAGED.mkdir(parents=True, exist_ok=True)
        progress.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    elif not progress.exists() or read(progress) != report:
        raise ValueError('Saved staging progress differs; review changes and run --write-progress')
    print(json.dumps({k: report[k] for k in (
        'target_dialogue_messages', 'newly_retranslated_drafts',
        'changed_from_installed_draft', 'original_catalog_structure_checked',
        'new_drafts_installed_in_rom', 'new_corpus_font_fit')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
