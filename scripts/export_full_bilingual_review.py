#!/usr/bin/env python3
"""Export the exact alpha3 authoring bank for its owner's manual review.

Retail English stays in ignored private packets; never commit the packet.
Markdown suggestions are page-level proposals, not automatic control rewrites.
"""
from pathlib import Path
import argparse, hashlib, json, re, shutil, sys, zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'scripts')]
from export_translation_review import pages
from ootfa.translation import validate_translation_segments


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(output):
    output = Path(output).resolve()
    if not output.is_relative_to(ROOT/'private') or output.exists() or output.with_suffix('.zip').exists():
        raise ValueError('Use a new ignored private directory')
    pins = json.loads((ROOT/'native/oot_v10_v07_font/fit-pins.json').read_text())
    catalog_path = ROOT/'private/messages-catalog.json'
    if sha(catalog_path) != pins['catalog_sha256']:
        raise ValueError('Original English catalog changed')
    catalog = json.loads(catalog_path.read_text())
    drafts = {}
    for relative, digest in pins['translations'].items():
        path = ROOT/relative
        if sha(path) != digest:
            raise ValueError('Alpha3 translation input changed: '+relative)
        drafts.update({e['id']: e for e in validate_translation_segments(catalog, json.loads(path.read_text()))})
    entries = [e for e in catalog['entries'] if not e.get('internal')]
    if set(drafts) != {e['id'] for e in entries}:
        raise ValueError('Full source/translation coverage differs')
    fit_path = ROOT/pins['fit_report']
    if sha(fit_path) != pins['fit_report_sha256']:
        raise ValueError('Alpha3 fit changed')
    installed = {e['id'] for e in json.loads(fit_path.read_text())['selected_messages']}
    output.mkdir(parents=True)
    markdown = output/'markdown'; markdown.mkdir()
    bindings, editable, index, baseline = [], [], [], []
    expected_pages = {}
    page_count = segment_count = 0
    for start in range(0, len(entries), 50):
        batch = entries[start:start+50]
        name = f'{start//50+1:02d}_{batch[0]["id"]}-{batch[-1]["id"]}.md'
        lines = ['# بازبینی دیالوگ‌ها', '',
                 'فقط متن زیر «ویرایش شما» و «یادداشت شما» را تغییر دهید. شناسه‌ها و علامت‌های مرزی ثابت بمانند.',
                 'این ترتیب بر اساس شناسه است، نه ترتیب رخدادهای داستان.', '']
        for source in batch:
            identifier = source['id']; draft = drafts[identifier]
            english_texts = [t['text'] for t in source['source_tokens'] if t['type']=='text']
            english = pages(source['source_tokens'], english_texts)
            persian = pages(source['source_tokens'], draft['texts'])
            if len(english) != len(persian):
                raise ValueError('Original page mapping changed: '+identifier)
            lines += [f'## پیام {identifier}', '',
                      f'تعداد صفحه: {len(persian)} | وضعیت: '+('نصب‌شده در alpha3' if identifier in installed else 'کنترلِ بدون متن؛ نصب نشده'), '']
            index.append({'id':identifier, 'file':'markdown/'+name, 'pages':len(persian),
                          'text_segments':len(english_texts), 'installed_in_alpha3':identifier in installed})
            bindings.append({'id':identifier,'source_sha256':source['source_sha256'],
                             'source_tokens':source['source_tokens'],
                             'page_text_indices':[p['text_indices'] for p in persian]})
            editable.append({'id':identifier,'source_sha256':source['source_sha256'],
                             'english_texts':english_texts,'texts':list(draft['texts']),
                             'reviewed':False,'note':''})
            baseline.append({'id':identifier,'source_sha256':source['source_sha256'],
                             'status':'draft','texts':list(draft['texts'])})
            for number,(en,fa) in enumerate(zip(english,persian),1):
                expected_pages[(identifier,number)] = fa['text']
                lines += [f'### صفحهٔ {number}', '', '**انگلیسی اصلی:**', '```text',en['text'],'```', '',
                          '**فارسی فعلی در alpha3:**','```text',fa['text'],'```','',
                          '**ویرایش شما:**',f'<!-- OOTFA_EDIT {identifier} PAGE {number} -->',
                          '```text',fa['text'],'```',f'<!-- OOTFA_END_EDIT {identifier} PAGE {number} -->','',
                          '**یادداشت شما:**',f'<!-- OOTFA_NOTE {identifier} PAGE {number} -->','',
                          f'<!-- OOTFA_END_NOTE {identifier} PAGE {number} -->','']
                page_count += 1
            segment_count += len(english_texts)
        (markdown/name).write_text('\n'.join(lines), encoding='utf-8-sig')
    actual_pages = {}
    pattern = r'<!-- OOTFA_EDIT (0x[0-9A-F]{4}) PAGE (\d+) -->\n```text\n(.*?)\n```\n<!-- OOTFA_END_EDIT \1 PAGE \2 -->'
    for path in markdown.glob('*.md'):
        for identifier,number,text in re.findall(pattern,path.read_text(encoding='utf-8-sig'),re.S):
            key = (identifier,int(number))
            if key in actual_pages:
                raise ValueError('Duplicate editable page marker')
            actual_pages[key] = text
    if actual_pages != expected_pages:
        raise ValueError('Markdown edit areas differ from the exact current translation')
    for name, value in [('editable-dialogue.json',{'format':'ootfa-human-bilingual-edit-v1','entries':editable}),
                        ('baseline-do-not-edit.json',{'format':'ootfa-translation-segments-v1','entries':baseline}),
                        ('source-bindings-do-not-edit.json',{'entries':bindings}),('index.json',index)]:
        (output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    validate_translation_segments(catalog,{'format':'ootfa-translation-segments-v1','entries':baseline})
    # Verify every paired English and Persian segment against its exact source.
    for source, item in zip(entries,editable):
        assert item['english_texts']==[t['text'] for t in source['source_tokens'] if t['type']=='text']
        assert item['texts']==drafts[source['id']]['texts']
    shutil.copytree(ROOT/'translation-policy/helper-cb61ded3',output/'reference-policy')
    readme = f'''# بستهٔ بازبینی دستی دیالوگ‌های زلدا

این بسته از ترجمهٔ دقیق **alpha3 با فونت۰٫۷** تهیه شده است: {len(entries)} شناسه، {page_count} صفحه و {segment_count} قطعهٔ متن. {len(installed)} پیام در پچ نصب شده‌اند؛ دو مورد دیگر فرمان زمینهٔ بی‌متن‌اند. کدهای داخلی و راهنماها هم برای پوشش کامل حفظ شده‌اند. متن‌های تصویری منوها و عنوان‌ها جزو این بستهٔ دیالوگ نیستند.

## روش ساده: Markdown

۱. پوشهٔ `markdown` را باز کنید؛ هر فایل حداکثر۵۰ پیام دارد.
۲. زیر هر صفحه، انگلیسی اصلی و فارسی فعلی را بخوانید.
۳. فقط بخش **ویرایش شما** را به لحن دلخواه تغییر دهید؛ بخش از قبل با متن فعلی پر شده است. برای توضیح لحن یا گوینده از **یادداشت شما** استفاده کنید.
۴. نوشته‌های داخل `⟦...⟧` مثل NAME، TIME، دکمه‌ها و تصویر آیتم را حفظ کنید. شناسه، ترتیب و تعداد صفحه‌ها و گزینه‌ها، قیمت/تعداد و اطلاعات داستان تغییر نکنند. این علامت‌ها ترجمه نمی‌شوند.
۵. یک فایل یا حتی چند صفحه کافی است؛ همان فایل‌های ویرایش‌شده را برگردانید. لازم نیست تمام بسته را یک‌باره بررسی کنید.

می‌توانید جمله را آزادانه روان کنید؛ طول نهایی و سطربندی بعداً با فونت بازی بررسی می‌شود. ویرایش Markdown پیشنهاد صفحه‌ای است و خودکار جای کدهای رنگ/کنترل قرار نمی‌گیرد؛ هنگام ورود، تقسیم صحیح قطعه‌ها بازبینی می‌شود. در این مرحله با ویرایش فایل هیچ تغییری در ROM یا ترجمهٔ پروژه اعمال نمی‌شود.

## روش دقیق‌تر: JSON

در `editable-dialogue.json` فقط رشته‌های `texts` را تغییر دهید؛ تعداد و ترتیب آن‌ها ثابت بماند. `english_texts` اصل انگلیسیِ همان قطعه‌هاست. پس از بررسی پیام، `reviewed` را true کنید و توضیح را در `note` بنویسید. این روش مرز دقیق رنگ‌ها و کنترل‌ها را حفظ می‌کند. برای یک پیام، یک روش را انتخاب کنید؛ اگر هم Markdown و هم JSON را متفاوت ویرایش کردید، اولویت را در یادداشت روشن کنید.

فایل‌های دارای `do-not-edit` و `manifest.json` مبنای مقایسه‌اند؛ آن‌ها را ویرایش نکنید. متن فارسی فعلی پیش‌نویس است و لزوماً تأیید انسانی ندارد؛ آن را معیار کیفیت ندانید و با انگلیسی مقایسه کنید.

## واژه‌نامه و لحن

پوشهٔ `reference-policy` واژه‌نامه و پروندهٔ شخصیت‌ها را دارد. `glossary.json` اصطلاحات مصوب است؛ در `voices` گزینهٔ انتخاب‌شدهٔ هر شخصیت را ببینید. اگر می‌خواهید اصطلاح مصوب یا لحن شخصیت تغییر کند، در یادداشت صریحاً بنویسید. گوینده/محل برای همهٔ شناسه‌ها قطعی استخراج نشده؛ از روی حدس برچسب شخصیت نزدیم. ترتیب شناسه‌ها ترتیب داستان نیست.

برای شروعِ موارد گزارش‌شده: 1016 درخت دکو،1035 خانهٔ همه‌چیزدان‌ها،004C سپر دکو،5063/5067 سرباز و ساعت،40AF/40B1 ماهیگیری. فایل هر شناسه در `INDEX.md` آمده است. این بسته شامل ROM یا تصویر/صوت بازی نیست؛ متن انگلیسی برای بازبینی شخصی شماست.
'''
    (output/'README_FA.md').write_text(readme,encoding='utf-8-sig')
    (output/'INDEX.md').write_text('# فهرست شناسه‌ها\n\n|شناسه|صفحه|فایل|\n|---|---:|---|\n'+''.join(f'|{r["id"]}|{r["pages"]}|[{r["file"]}]({r["file"]})|\n' for r in index),encoding='utf-8-sig')
    manifest={'format':'ootfa-full-bilingual-review-v1','baseline':'alpha3 / v10-v07font',
              'catalog_sha256':pins['catalog_sha256'],'translation_inputs':pins['translations'],
              'fit_report_sha256':pins['fit_report_sha256'],'messages':len(entries),
              'installed_messages':len(installed),'pages':page_count,'text_segments':segment_count,
              'markdown_batches':(len(entries)+49)//50,'edits_applied':False,
              'files':{str(p.relative_to(output)):sha(p) for p in sorted(output.rglob('*')) if p.is_file()}}
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    archive=output.with_suffix('.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted(output.rglob('*')):
            if p.is_file():z.write(p,str(p.relative_to(output)))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for relative,digest in manifest['files'].items():
            assert hashlib.sha256(z.read(relative)).hexdigest()==digest
    return {'path':str(archive.relative_to(ROOT)), 'sha256':sha(archive),'bytes':archive.stat().st_size,
            **{k:manifest[k] for k in ('messages','installed_messages','pages','text_segments','markdown_batches')}}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    print(json.dumps(export(parser.parse_args().output),ensure_ascii=False,indent=2))
