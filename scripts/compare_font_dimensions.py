#!/usr/bin/env python3
"""Targeted native-cell/textbox measurements, without emulator or game-wide QA."""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'),str(ROOT/'scripts')]
from ootfa.shaping_v3 import cluster_glyph_bank, base_glyphs
from ootfa.stream_v6 import compile_stream, StreamError
from ootfa.font_profile_v5 import measure_font as logical_metadata
from fit_cluster_bank import load_legacy_helpers, CATALOG, SOURCE

DIRECTORY = ROOT/'private/font-choice-20261104'
def fit_message(entry,draft,meta,bad,metrics,helpers):
    tokens,reflow=helpers.layout_tokens(entry)
    ocarina=any(t.get('name')=='OCARINA' for t in tokens)
    errors={}
    policy_path=ROOT/'translations/font-choice-20261104/layout-policy.json'
    policy=json.loads(policy_path.read_text())['entries'].get(entry['id'],{}) if policy_path.exists() else {}
    for label,options in [('normal',{}),('compact',dict(compact_layout=True,max_lines=4,line_height=14,
                        allow_choices=True,compact_icon_offset=2)),('dense',dict(compact_layout=True,max_lines=4,
                        line_height=14,allow_choices=True,compact_icon_offset=2,compact_height=63))]:
        if ocarina and label!='compact':continue
        try:
            value=compile_stream(tokens,draft['texts'],meta,message_id=entry['id'],raw_limit=8192,
                                 stock_metrics=metrics,allow_ocarina=ocarina,
                                 soft_newlines=policy.get('soft_newlines',()),**options)
            unsupported={bad[r['glyph_index']] for r in value.records if r['type']=='glyph' and r['glyph_index'] in bad}
            if unsupported:raise StreamError(','.join(sorted(unsupported)))
        except StreamError as e:
            errors[label]=str(e);continue
        return {'id':entry['id'],'status':'fit','profile':label,'pages':len(value.report['pages'])}
    return {'id':entry['id'],'status':'refused','reasons':errors}


def main(output):
    output=output.resolve()
    if not output.is_relative_to(ROOT/'private') or output.exists():
        raise ValueError('Use a fresh private output directory')
    catalog=json.loads(CATALOG.read_text());helpers=load_legacy_helpers()
    inputs=['translations/cluster-bank-20261103/dialogue-fa-drafts.json',
            'translations/cluster-bank-20261103/fit-revisions.json',
            'translations/font-quality-20261104/dialogue-fixes.json',
            'translations/font-quality-20261104/fit-bold-revisions.json',
            'translations/font-choice-20261104/fit-revisions.json']
    drafts={}
    for name in inputs:drafts.update({e['id']:e for e in json.loads((ROOT/name).read_text())['entries']})
    selected=set(e['id'] for e in json.loads((ROOT/inputs[1]).read_text())['entries'])
    prior=json.loads((ROOT/'private/font-quality-fit-20261104-b2/fit-report.json').read_text())
    selected.update(e['id'] for e in prior['selected_messages'] if e['font_key']=='bold11')
    selected.update(e['id'] for e in catalog['entries'] if any(t.get('name') in ('TIME','OCARINA') for t in e['source_tokens']))
    selected.update(['0x109A','0x1035','0x10D1','0x1034','0x1016','0x00A4','0x0338','0x006B','0x009F','0x0089'])
    selected.update(e['id'] for e in json.loads((ROOT/inputs[-1]).read_text())['entries'])
    entries=[e for e in catalog['entries'] if e['id'] in selected]
    lines=helpers.lines_for(entries,drafts)
    keys=base_glyphs()|set(map(chr,range(32,127)))
    for line in lines:keys.update(cluster_glyph_bank(line))
    keys=sorted((k for k in keys if len(k)==1),key=ord)+sorted(k for k in keys if len(k)>1)
    original=helpers._checked(SOURCE/'src/code/z_message.c',helpers.MESSAGE_SHA)
    metrics=helpers.legacy.derive_name_metrics((ROOT/'private/base-us-10.z64').read_bytes(),original)['metrics']
    fonts=sorted(DIRECTORY.glob('*.ttf'))+[ROOT/'assets/fonts/Vazirmatn-Regular.ttf',ROOT/'assets/fonts/Vazirmatn-SemiBold.ttf']
    report={'scope':'targeted-long/previously-refused/fallback/TIME/OCARINA dimension-only; no gameplay test',
            'target_messages':len(entries),'target_ids':[e['id'] for e in entries],'results':[]}
    output.mkdir(parents=True,exist_ok=False)
    for path in fonts:
        for pixels in (12,13,14):
            meta,bad,cells=logical_metadata(path,pixels,keys)
            values=[fit_message(e,drafts[e['id']],meta,bad,metrics,helpers) for e in entries]
            row={'font':path.stem,'size':pixels,'sha256':meta['font_sha256'],'fits':sum(v['status']=='fit' for v in values),
                 'total':len(values),'unusable_cell_counts':dict(Counter(bad.values())),
                 'messages':values}
            report['results'].append(row)
            prefix=output/(path.stem+'-'+str(pixels));prefix.mkdir()
            (prefix/'font.json').write_text(json.dumps(meta,ensure_ascii=False)+'\n');(prefix/'glyphs.i4').write_bytes(cells)
            (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
            print(path.stem,pixels,row['fits'],'/',len(values),row['unusable_cell_counts'],flush=True)
    (output/'summary.json').write_text(json.dumps({**report,'results':[{k:v for k,v in r.items() if k!='messages'} for r in report['results']]},ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    main(parser.parse_args().output)
