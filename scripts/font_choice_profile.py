"""Source-bound font-choice layout profiles shared by fit and installation."""
from copy import deepcopy
import json
from pathlib import Path
from ootfa.stream_v6 import compile_stream, encode_stream, decode_stream, StreamError

ROOT = Path(__file__).resolve().parents[1]
LAYOUT_POLICY = ROOT/'translations/font-choice-20261104/layout-policy.json'


def compile_profile(entry, draft, font, metrics, helpers):
    tokens, reflow = helpers.layout_tokens(entry)
    policy = json.loads(LAYOUT_POLICY.read_text())['entries'].get(entry['id'], {})
    if policy and policy['source_sha256'] != entry['source_sha256']:
        raise ValueError('Visual reflow is bound to a different original message')
    ocarina = any(t.get('name') == 'OCARINA' for t in tokens)
    failures = {}
    for label, options in (
        ('normal', {}),
        ('compact', dict(compact_layout=True, max_lines=4, line_height=14,
                         allow_choices=True, compact_icon_offset=2)),
        ('dense', dict(compact_layout=True, max_lines=4, line_height=14,
                       allow_choices=True, compact_icon_offset=2, compact_height=63)),
    ):
        if ocarina and label != 'compact':
            failures[label] = 'OCARINA requires the compact header profile'
            continue
        try:
            result = compile_stream(tokens, draft['texts'], font, message_id=entry['id'],
                                    raw_limit=8192, stock_metrics=metrics, allow_ocarina=ocarina,
                                    soft_newlines=policy.get('soft_newlines', ()), **options)
        except StreamError as error:
            failures[label] = str(error)
            continue
        records = [deepcopy(r) for r in result.records if r['type'] != 'padding']
        if helpers.source_controls(records) != [t for t in tokens if t['type'] not in {'text', 'padding'}]:
            raise ValueError('Source controls changed: ' + entry['id'])
        wire = encode_stream(records)
        if ((len(wire)+3) & ~3) > 8192:
            failures[label] = 'Aligned DMA exceeds8192'
            continue
        if encode_stream(decode_stream(wire)) != wire:
            raise ValueError('Wire roundtrip differs: ' + entry['id'])
        value = result.to_dict()
        value.update(data_hex=wire.hex(), records=records, profile=label)
        value['report']['declared_reflow'] = reflow
        return value, failures
    return None, failures
