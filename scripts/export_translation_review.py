#!/usr/bin/env python3
"""Make a human-readable Persian review packet without changing translations.

Retail English text is emitted only to ignored private outputs. Public packets
contain existing Persian drafts, IDs and hashes, never extracted retail text.
Returned suggestions require human/model review before editing fixed segments.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IDS = ('0x1099', '0x109A', '0x102F', '0x10D0', '0x10D1', '0x1030',
               '0x1034', '0x0037', '0x0034', '0x00DC', '0x0310', '0x1004',
               '0x1017', '0x1037')
CONTEXT = {
    '0x1099': 'درخت دکو ناوی را صدا می‌زند',
    '0x109A': 'معرفی جنگل و درخواست کمک درخت دکو',
    '0x102F': 'شروع حرف‌های میدو در مسیر درخت دکو',
    '0x10D0': 'ادامهٔ گفت‌وگوی میدو، بخش اول',
    '0x10D1': 'ادامهٔ گفت‌وگوی میدو، بخش دوم',
    '0x1030': 'پایان گفت‌وگوی نخست میدو',
    '0x1034': 'میدو و تجهیزات لینک',
    '0x0037': 'معرفی چوب دکو', '0x0034': 'معرفی فندق دکو',
    '0x00DC': 'معرفی دانه‌های دکو برای تیرکمان',
    '0x0310': 'تابلوی محوطهٔ تمرین جنگل',
}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def pages(tokens, texts):
    result, current, indices, index = [], [], [], 0
    for token in tokens:
        kind, name = token['type'], token.get('name')
        if kind == 'text':
            current.append(texts[index]); indices.append(index); index += 1
        elif name == 'NEWLINE':
            current.append('\n')
        elif name in {'BOX_BREAK', 'BOX_BREAK_DELAYED', 'END'}:
            result.append({'text': ''.join(current), 'text_indices': indices})
            current, indices = [], []
        elif kind in {'insert', 'icon'}:
            current.append('⟦' + ('نام بازیکن' if name == 'NAME' else name) + '⟧')
        elif name == 'ITEM_ICON':
            current.append('⟦تصویر آیتم⟧\n')
        elif name in {'TWO_CHOICE', 'THREE_CHOICE'}:
            current.append('\n⟦گزینه‌ها⟧\n')
    if index != len(texts):
        raise ValueError('Text-segment count differs from the source')
    return result


def export(output, identifiers, with_source=False):
    output = output.resolve()
    if with_source and not output.is_relative_to((ROOT / 'private').resolve()):
        raise ValueError('Extracted English dialogue must stay in a private packet')
    if output.exists():
        raise FileExistsError('Use a new packet path; never replace user review work')
    catalog = {e['id']: e for e in json.loads((ROOT / 'private/messages-catalog.json').read_text())['entries']}
    drafts, origins = {}, {}
    for path in sorted((ROOT / 'translations/fa').glob('*.json')):
        value = json.loads(path.read_text())
        if value.get('format') == 'ootfa-translation-segments-v1':
            for entry in value['entries']:
                drafts[entry['id']], origins[entry['id']] = entry, str(path.relative_to(ROOT))
    lines = ['بستهٔ بازبینی فارسی زلدا — مرحلهٔ اول', '',
             'فقط متن زیر «پیشنهاد شما» را روان‌تر کنید؛ بخش‌های دیگر برای مقایسه‌اند.',
             'شمارهٔ پیام و صفحه را نگه دارید. نوشته‌های داخل ⟦...⟧ مثل نام بازیکن و دکمه‌ها تغییر نکنند.',
             'معنی و تعداد صفحه‌ها حفظ شود؛ جمله‌ها طبیعی، کوتاه و قابل‌فهم باشند.',
             'همهٔ فایل اجباری نیست؛ حتی پنج پیام یا چند صفحهٔ اول هم مفید است.',
             'نام‌های آشنا: لینک، زلدا، های‌رول، ناوی، درخت بزرگ دکو و میدو.',
             'پس از پایان همین فایل را برگردانید؛ واردکردن پیشنهادها و بررسی فنی بر عهدهٔ ادامه‌دهندهٔ پروژه است.', '']
    manifest = {'format': 'ootfa-human-review-packet-v1', 'project_head': subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'includes_retail_source': with_source, 'suggestions_applied': False, 'messages': []}
    for identifier in identifiers:
        source, draft = catalog[identifier], drafts[identifier]
        original_texts = [t['text'] for t in source['source_tokens'] if t['type'] == 'text']
        original, current = pages(source['source_tokens'], original_texts), pages(source['source_tokens'], draft['texts'])
        if len(original) != len(current):
            raise ValueError('Review pages lost their original bindings')
        context = CONTEXT.get(identifier, 'گفت‌وگو یا راهنمای آغاز بازی')
        entry = {'id': identifier, 'context': context, 'source_sha256': source['source_sha256'],
                 'draft_file': origins[identifier], 'draft_sha256': digest(draft), 'pages': []}
        for number, (english, persian) in enumerate(zip(original, current), 1):
            lines += [f'===== پیام {identifier} | صفحه {number} از {len(current)} =====', f'زمینه: {context}', '']
            if with_source:
                lines += ['متن انگلیسی:', english['text'], '']
            lines += ['فارسی فعلی:', persian['text'], '', 'پیشنهاد شما:', persian['text'], '', '===== پایان صفحه =====', '']
            entry['pages'].append({'number': number, 'text_indices': persian['text_indices'],
                                   'current_page_sha256': digest(persian['text'])})
        manifest['messages'].append(entry)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text('\n'.join(lines), encoding='utf-8-sig')
    manifest['packet_sha256'] = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix('.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    return {'path': str(output), 'messages': len(identifiers),
            'pages': sum(len(e['pages']) for e in manifest['messages']),
            'sha256': manifest['packet_sha256'], 'includes_retail_source': with_source}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--with-source', action='store_true')
    parser.add_argument('--ids', nargs='+', default=list(DEFAULT_IDS))
    args = parser.parse_args()
    if len(args.ids) != len(set(args.ids)):
        parser.error('Message IDs must be unique')
    print(json.dumps(export(args.output, args.ids, args.with_source), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
