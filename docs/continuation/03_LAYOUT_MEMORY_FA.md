# دستورکار چیدمان، حافظه و نصب بانک — B10 تا B13

هدف: قرارگرفتن همهٔ پیام‌های قابل‌ترجمه در ROM اصلی، با چیدمان خوانا و بودجهٔ واقعی N64/۴MB.
این سند نتیجهٔ اجرا نیست؛ معیار و مسیر ادامه را نگه می‌دارد.

## آخرین نتیجهٔ B11/B12: v0.6 ساخته شد

1862پیام/2958صفحه نصب وCRC/readback/relocation/BPS تأیید شد. تمام10صفحه109A و4خط داخلکادر رویRice4MB مشاهده شد؛137main+12nativev4 پاس است. 252ردشده و57چیدمان باقی‌اند؛ activeQ10 مسیرطبیعی‌میدو/آیتم را ادامه می‌دهد. [handoff](../HANDOFF_V06_20261101_FA.md) و راهنمای05 مرجعند. buildفعلی تکرار نشود.

## تاریخچهٔ زیرگام B11/B12 پس از گزارش گوشی

بندهای v2 و «v3 غایب» پایین تاریخی‌اند. نمونهٔ v0.5 ساخته و push شده و کاربر
اجرای محدود روی A02s/M64Plus FZ را گزارش کرده است. نقص آغاز بازی فقط میدو نیست:
0x109A ده‌صفحه‌ای به‌علت چهار خط و raw=3802 و 0x10D1 شش‌صفحه‌ای با raw=1494
منتخب نبودند. مرز صفحه‌ها حفظ شود؛ actor میدو از شمارهٔ صفحه برای انیمیشن استفاده می‌کند.

کد میزبان v4 در `native/oot_v4` شامل بافر مستقل تراز‌شدهٔ8192، کنترل DMA پیش از
کپی و سبک12px فشرده با بسته‌بندی جوهر واقعی است. پنج تست profile،32 تست stream،
مجموعهٔ اصلی136 تست و دو تست C/pixel با strict/sanitizer گذشته‌اند. تست continuation
پس از اضافه‌شدن پوشهٔ review به source hash نیز7/7 گذشت. adapter سورس اکنون موجود است و12تست nativev4 گذشت؛ ROM تازه
هنوز ساخته نشده است. fit=1862پیام/2958صفحه،543جدید/0حذف/252رد ثبت شد. اندازهٔ
واقعی اطلس عادی12px است (14 سقف انتخاب بود)؛ همهٔ1319wire قبلی یکسانند. مشخصات و قدم دقیق بعدی در `NEXT_PATCH_V06_FA.md`
و `native/oot_v4/README.md` ثبت است. prepare.py و دوatlas آماده‌اند؛ native/oot_v4/build.py --stage generate و سپس
--stage build، readback و اجرای4MB قدم بعدند. v0.5 بازنویسی نشود.
پیش از کار: `AGENTS.md`، [PROGRESS_FA](../PROGRESS_FA.md)، `PROJECT_STATE.json` و [برنامهٔ اجرا](../EXECUTION_PLAN_FA.md) خوانده شوند.
برای قرارداد موتور و E09 به [دستورکار موتور](02_ENGINE_FA.md) رجوع کنید؛ تغییر آن‌ها باید این سند را نیز تازه کند.

## وضعیت واقعی و حدود فعلی

- بانک v2 شامل ۱۰۸۹ پیام/۱۳۹۸ صفحه است و همهٔ streamهای منتخب از ROM واقعی تطبیق یافته‌اند؛ پلی‌ترو کامل نیست.
- خط مبنای گزارش v2: ۶۰۶ پیام دارای ویژگی بی‌پشتیبان و ۴۱۹ دارای مانع اندازه/چیدمان؛ دسته‌ها به نسخهٔ compiler وابسته‌اند.
- ۴۱۹ شامل ۳۸۸ مورد چهارخطی، چهار مورد عرض و ۲۷ مورد raw است؛ رفع یک مانع، پذیرش نهایی پیام را تضمین نمی‌کند.
- raw stock برابر۱۲۸۰ بایت برای پیام، decoded برابر۲۰۰ بایت در صفحه، cache برابر۱۲۰ texture و anchor برابر۸ در صفحه است.
- بزرگ‌ترین پیام نصب‌شده با padding برابر۱۲۷۶ بایت است؛ فقط چهار بایت حاشیه دارد.
- مختصات پیش‌فرض متن نسبت به `(40, R_TEXTBOX_Y+8)`، عرض۲۴۰ و line-height=۱۶ است؛ حد descriptor به‌معنای جا شدن textbox نیست.
- گزارش تاریخی v3، ۱۳۱۹ پیام/۱۷۰۶ صفحه را نشان می‌دهد؛ sourceهای v3 غایب و build آن planned-not-generated است.
- helper با چهارخط+wrap، ۱۴۱۸ مورد می‌شمارد؛ این فقط آزمایش compiler است، نه اثبات RAM/خوانایی/حفظ منطق.
- L10 draftها را اصلاح کرده و fit v2 پیش/پس آن ۱۰۸۹ با IDهای یکسان مانده؛ ROMهای قبلی بازسازی نشده‌اند.

## پیش‌نیازها و دروازه‌ها

۱. B10 روی v2 موجود پس از R00 ممکن است؛ اجرای نسخهٔ v3 منتظر R01 و source قابل‌ردیابی است.
۲. G0 و B10 برای نمونه‌های B11 لازم‌اند؛ R02 باید پایه و مقصد build مستقل و ماندگار را آماده کند.
۳. E09 پیش از build تازهٔ موتور بسته شود؛ advance تنها، حریم جوهر نیست و `j`/NAMEهای f,T دروازهٔ بازند.
۴. B12 پس از سیاست B11 و گزارش تازه؛ B13 پس از G1، B11 و B12 انجام شود.
۵. raw/decoded/cache/anchor را افزایش کورکورانه ندهید؛ `MessageContext`/`PlayState` ABI و offsetهای حساس دارند.
۶. متن/چیدمان کامل۲۱۱۴ پیام را یکجا در RAM ثابت نگذارید؛ داده در ROM و بارگذاری محدود و روشن باشد.

## B10 — گزارش fit بازتولیدپذیر

۱. commit و هش catalog، ۹ فایل ترجمه، font، compiler و گزینه‌های width/line-height/max-lines/wrap را ثبت کنید.
۲. فقط فایل‌های قالب `ootfa-translation-segments-v1` وارد merge شوند؛ UI/glossary جزو بانک پیام نیستند.
۳. برای هر ID: status، علت دقیق، صفحه/خط، عرض و bbox جوهر، raw با padding، decoded/cache/anchor ثبت شود.
۴. سه حالت «خطوط اصلی»، «wrap» و «چهارخط+wrap پژوهشی» جدا باشند؛ هیچ حالت پژوهشی خودکار نصب نشود.
۵. IDهای منتخب با ترتیب و hash ثابت ذخیره و added/lost/refused نسبت به مبنای قبلی گزارش شوند.
۶. E09 و هر E بعدی، تغییر ترجمه یا atlas، گزارش تازه می‌خواهند؛ اعداد قدیمی در summary جای اجرای تازه نیستند.

فرمان موجود helper برای غربالگری v2؛ ورودی‌ها خوانده و خروجی در مقصد یکتای جدید نوشته می‌شود:

```bash
cd /workspace/zelda
ootfa_fit_dir=$(mktemp -d /workspace/zelda/private/fit-B10-XXXXXX)
PYTHONPATH=/workspace/ootfa-helper .venv/bin/python -m ootfa_qa.fit_report \
  --zelda-src /workspace/zelda/src --rom private/base-us-10.z64 \
  --font assets/fonts/Vazirmatn-Regular.ttf --translations translations/fa \
  --work "$ootfa_fit_dir/work" --out "$ootfa_fit_dir/reports"
```

helper خلاصه می‌نویسد؛ برای حفظ نتیجهٔ ریز موجود API نیز در همان shell اجرا شود:

```bash
PYTHONPATH=/workspace/ootfa-helper .venv/bin/python - "$ootfa_fit_dir" <<'PY'
import json, sys
from pathlib import Path
from ootfa.stream import corpus_fit_report
from ootfa.translation import merge_translations
from ootfa_qa.fit_report import load_translations
out = Path(sys.argv[1])
catalog = json.loads(Path('private/messages-catalog.json').read_text())
merged = merge_translations(catalog, load_translations('translations/fa'))
font = json.loads((out / 'work/font/font.json').read_text())
for label, opts in [('source-lines', {}), ('wrap', {'auto_wrap': True}),
                    ('four-line-research', {'max_lines': 4, 'auto_wrap': True})]:
    report = corpus_fit_report(merged, font, **opts)
    target = out / 'reports' / (label + '-detail.json')
    with target.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
print(out)
PY
```

نام پوشهٔ چاپ‌شده و هش ورودی/خروجی را نگه دارید؛ کاتالوگ خصوصی باید به همین base پین‌شده تعلق داشته باشد.
این runner API فعلی v2 را صدا می‌زند؛ v3 را از `.pyc` بارگذاری نکنید؛ پس از R01 entrypoint واقعی تازه ثبت شود.
پذیرش B10: گزارش ریز قابل‌بازتولید، ID/hash و اختلاف‌ها، علت refusal بدون حذف پنهان متن؛ هنوز هیچ ROM تأیید نشده است.

## B11 — متن چهارخطی و reflow

۱. پیام‌های ردشده را با textbox، actor، cutscene، سرعت/رویداد و وجود انتخاب دسته‌بندی کنید؛ `rest-*` دستهٔ داستان نیست.
۲. دو نمونهٔ مستقل بسازید: reflow/صفحه‌بندی صریح و فونت فشردهٔ خوانا؛ font size، baseline و ارتفاع جوهر واقعی ثبت شود.
۳. صفحهٔ چهارخطی را صرفاً با `max_lines=4` قبول نکنید؛ حد y و ارتفاع واقعی textbox/fade/سایه مهم‌اند.
۴. برای تغییر page boundary، نگاشت source-token/page→target-token/page نوشته و timing/actor بررسی شود.
۵. EVENT، TEXTID، PERSISTENT، FADE، BOX_BREAK_DELAYED و انتخاب‌ها مانع تبدیل خودکارند؛ نبودشان هم تضمین امنیت نیست.
۶. NEWLINE، BOX_BREAK یا `\f` مخفیانه اضافه نشود؛ تبدیل intentional باید نسخه و گزارش روشن داشته باشد.
۷. ۳۲۲ نامزد split و ۶۶ حساس helper فقط heuristic‌اند؛ هر نمونه مسیر دستیابی و رفتار پایه داشته باشد.
۸. نمونه‌ها در اندازهٔ اصلی داخل بازی و روی گوشی بررسی شوند؛ glyph فشرده نباید نقطه‌ها/نیم‌فاصله را ناخوانا کند.
پذیرش: سیاست انتخاب‌شده با شواهد، حفظ کنترل/زمان‌بندی، fit جوهر و خوانایی؛ افزایش شمار compiler به‌تنهایی کافی نیست.

## B12 — پیام بزرگ و بارگذاری محدود

۱. از fit تازه موارد raw را انتخاب و طول کامل همراه alignment/padding را حساب کنید؛ حد روی پیام کامل است.
۲. رکورد فشرده‌تر یا بارگذاری صفحه‌ای را با هزینهٔ ROM/RAM/CPU مقایسه و protocol version را صریح کنید.
۳. encoder، decoder، scanner، generator، readback و تست‌ها باید قرارداد مشترک داشته باشند؛ تغییر یک طرف ممنوع است.
۴. DMA باید پیش از نوشتن اندازه را کنترل کند؛ خطا به پایان امن صفحه برود، نه خواندن/نوشتن خارج بافر.
۵. طول‌های مرزی، دادهٔ بریده، subtype/glyph نامعتبر، operand شبیه opcode، alignment و padding آزمایش شوند.
۶. raw/decoded/cache/anchor هم‌زمان نزدیک حد، نام پویا و چندصفحه با reset کامل side-buffer بررسی شوند.
۷. اندازهٔ side-buffer/atlas و هزینهٔ بارگذاری/نمایش در۴MB ثبت شود؛ بدون دلیل ABI ساختارهای بازی تغییر نکند.
پذیرش: Python/C با oracle مستقل، sanitizer، build/readback و سناریوی۴MB؛ کد کامپایل‌شده به‌تنهایی اثبات DMA امن نیست.

## B13 — نصب کل بانک

۱. پس از G1 و پذیرش B11/B12، فقط خروجی‌های مجاز fit با ID/count/hash پین‌شده انتخاب شوند؛ refusal صفرِ پنهان وجود نداشته باشد.
۲. generator فقط English MSG منتخب را در سورس پین‌شده تغییر دهد؛ جفت‌های JPN/NES و bankهای دیگر حفظ شوند.
۳. build تازه در مقصد مستقل `private/builds/` باشد؛ ROM و گزارش‌های نسخه‌های قبلی بازنویسی نشوند.
۴. گزینه‌های اصلی `VERSION=ntsc-1.0 REGION=US COMPARE=0` حفظ شوند؛ COMPARE فقط مقایسه با pristine را غیرفعال می‌کند.
۵. پس از recompression، CRC6105 مستقل و BPS roundtrip به target دقیق تأیید شوند.
۶. جدول جابه‌جا‌شده با symbol واقعی linker map خوانده و هر stream نصب‌شده از ROM واقعی با generated bytes تطبیق یابد.
۷. unselected، Japanese/staff، font اصلی و DMAهای غیرهدف با پایه/خروجی مرجع مقایسه شوند؛ استثنای bookkeeping صریح باشد.
۸. پوشش۲۱۱۴ پیام با فهرست ID اثبات شود؛ «تمام draftها وجود دارند» یا «تمام منتخب‌ها readback شدند» کافی نیست.
پذیرش G2: تمام پیام‌های قابل‌ترجمه نصب/بازخوانی، بدون overflow یا ویژگی بی‌پشتیبان؛ هنوز تأیید ادبی/پلی‌ترو/Android/Windows نیست.

## اعتبارسنجی موجود، شاهد و ادامه

از ریشهٔ پروژه؛ این فرمان‌ها موجودند، نه تست featureهای هنوز ساخته‌نشده:

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_stream.py' -v
.venv/bin/python -m unittest discover -s native/oot_v2 -p 'test_*.py' -v
.venv/bin/python -m unittest discover -s tests -v
```

فرمان strict C99/sanitizer در [دستورکار موتور](02_ENGINE_FA.md) است؛ skip نبود pristine را pass ننویسید.
`native/oot_v2/build_supported.py` فقط فهرست تاریخی۱۰۸۹تایی را می‌سازد؛ فرمان نصب بانک کامل یا v3 نیست و defaultهایش `/tmp` هستند.
پس از R01/R02، فرمان generator/build نسخهٔ جدید ابتدا از source واقعی بررسی و سپس در این دستورکار ثبت شود.
برای هر B: input hash، protocol/options، ID selection، گزارش ریز، هزینهٔ حافظه، exit code و passed/failed/skipped/unrun ثبت شوند.
پیش از build طولانی source/test را ذخیره کنید؛ دادهٔ استخراج‌شده، تصویر، ROM و save خصوصی و خارج Git بمانند.
پس از زیرمرحله، کارت B مربوط و next_action/active_task در tasks.json و شرح PROGRESS را تازه کنید؛ سپس این دستورکار و `scripts/checkpoint.py`. next_step از کارت فعال به state منتقل می‌شود؛ `scripts/resume.py --check` باید سازگاری را تأیید کند.
checkpoint پوشش/هش را تازه می‌کند؛ گزارش قدیمی fit را به گزارش تازه تبدیل یا Bها را خودکار قبول نمی‌کند.
commit/bundle و push تأییدشدهٔ کد طبق دستورکار عمومی؛ پشتیبان خصوصی مستقل ثبت شود تا ادامه به `/tmp` و چت وابسته نباشد.
