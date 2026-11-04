# ادامهٔ انتخاب فونت و جاگیری متن — ۲۰۲۶-۱۱-۰۴

این سند بر دستورهای قدیمی HANDOFF_FONT_QUALITY مقدم است. کاربر تصویر مرجع فرستاد و خواست فقط ابعاد متن‌های بلند/مشکل‌دار با چند فونت مقایسه شود؛ آزمون کل بازی اجرا نشود. مصرف توکن کم بماند: ابزار محلی، گزارش کوتاه، بازبینی فقط استثناها، استفادهٔ دوباره از ترجمه‌ها و شواهد سالم. در این مرحله هیچ شبیه‌ساز تازه‌ای اجرا نشده است.

## نتیجهٔ فعلی و انتخاب

۱۲ فایل/وزن از وزیر، وزیرمتن، آراد، استعداد و یکان در اندازه‌های۱۲/۱۳/۱۴ مقایسه شدند؛ یکان بوم منبع قابل‌شناسایی ندارد، با یکان‌بخ جایگزین نشده و آزمایش‌شده ادعا نشود. پرسش لینک/نام لاتین آن منتظر پاسخ است. منابع و مجوزها در private/font-choice-20261104/downloaded-sources.json؛ نسخه‌های۱۳/۱۴ تعدادی از حروف را در سلول۱۶×۱۶ جا نمی‌دهند.

انتخاب تولید: **وزیرمتن Medium500،۱۲px واقعی، gamma0.75**؛ assets/fonts/Vazirmatn-Medium.ttf، SHA b986623e4ddef10755e04be39f8ea7bcb1dc08bfe8dd0aa6af395736f256ad4a. فونت اصلی بدون تغییر با OFL است؛ هندسه کشیده/بریده نشده. تولید از شکل‌دهی logical-context در HarfBuzz و بیت‌مپ FreeType استفاده می‌کند، تا فونت‌هایی مثل استعداد با alias نمایشی خالی، موفقیت کاذب نگیرند. liga/rlig/calt/clig/kern خاموش‌اند، mark/mkmk فعال. kern خاموش است چون advance سلول مستقل از همسایه باید بماند؛ آزمون مستقل همان خطای یک‌پیکسلی را پیدا کرد و اصلاح شد.

`font_profile_v5.py`/`glyph_raster_v5.py` تازه‌اند؛ نسخه‌های قدیمی فریز هستند. ابزار Python به extra fonts در pyproject نیاز دارد: freetype-py2.5.1 و libharfbuzz سیستم؛ در محیط نصب است. `stream_v6.py` همان wirev4 و محدودیت بافر را حفظ می‌کند. آیکن compact۱۲px به‌علاوه۱pxسایه رزرو می‌کند ولی guard قدیمیX<=224 رعایت می‌شود. فلش گزینه‌ها بر جوهر واقعی متن وسط‌چین عمودی است؛ جدول cursorY مستقل قبلی مصرف می‌شود. این کار۱۳استثنا را بدون کاهش اندازه رفع کرد.

۶بازنویسی هم‌معنی و draft در translations/font-choice-20261104/fit-revisions.json است؛ واژه‌نامه/لحن helper حفظ شود. برای40B1 فقط NEWLINE شماره۲ از نظر بصری soft است؛ خود کنترل، FISH_INFO، NAME و ترتیب reveal در wire حفظ‌اند. این سیاست source-bound در layout-policy.json است؛ choices و OCARINA از softreflow منع‌اند. متن رکورد در سه سطر جا می‌شود. 40AF مورد مشابه تازه‌ای از fit نصب بود و به بسته افزوده شد.

## وضعیت fit و ساخت

fit نهایی: `private/font-choice-fit-20261104-c3/fit-report.json`، SHA **2e3cf051e3486db0f4cf0a76ddf2d4b4ac4bf34225aec958f62885c6b350a1c7**.
تمام۲۱۱۲پیام/۳۴۱۴صفحه/۱۴۳صفحه‌انتخاب با همان۱۲Medium جا می‌شوند؛ هیچ۱۱px/fallback نیست. تنها0300/088B کنترل BACKGROUND بی‌متن‌اند. اطلس۲۰۰سلول/۲۵۶۰۰بایت با سه آیکنstock دقیق A/B/C؛ جدولrow۲۰۰بایت،shift[-2,0]. نسبت به alpha1،۵۸۷۲بایت اطلس کمتر است. این fit نصب خودکار است، آزمون بازی محسوب نمی‌شود.

کارخانهٔ مستقل `native/oot_v9_font_choice/` آماده است. runtime بایت‌به‌بایت همان v8a2 است: رفع آیکن‌های ساز پس از cachewipe و نشانگر پایان زیر متن حفظ شده‌اند. فیلدهای داخلی V6/V7/V8 برای ABI قدیمی عمداً همان نام را دارند. مولد ترجمه/فونت/سیاست/پیکسل/shift را هش و بازتولید می‌کند؛ ساخت قبلی را دست‌کاری نکنید.

```bash
PYTHONPATH=src .venv/bin/python native/oot_v9_font_choice/build.py --stage generate
PYTHONPATH=src .venv/bin/python native/oot_v9_font_choice/build.py --stage build
```

درخت تازه private/builds/oot-v6a2-cluster-v7-fontchoice-20261104-a2، ROM/رکورد/خروجی private/ootfa-v9-fontchoice-20261104-a2* است. پیش از ساخت، checkpoint/commit/push و فضای دیسک را بررسی کنید. ساخت و بازخوانی نصب لازم است؛ بنا به درخواست جدید، playthrough/آزمون سراسری شبیه‌ساز راه نیندازید. اگر پچ تولید شد، محدودیت آزمون و شناسهٔ دقیق را در راهنمای فارسی بگویید.

پچ منتشرشدهٔ قبلی هنوز alpha1 است. دو فایل untracked بسته/راهنمای fontquality فقط draft قدیمی‌اند و به ROM اولِ دارای هم‌پوشانی نشانگر اشاره دارند؛ آن‌ها را بدون اصلاح TARGET_SHA/BUILD/اندازهٔ اطلس منتشر نکنید. بستهٔ تازه alpha2 باید مستقل باشد.

## شواهد و مصرف کم

گزارش‌های اولیه/شکست‌ها immutable در private/font-choice-20261104 باقی‌اند؛ measurements-tight-cells آزمایش ردشده است و نصب نشود (آیکن‌ها/anchorها نسبت به baseline جابه‌جا می‌شوند). measurements-kern0-final مقایسهٔ نهایی با سیاست kern0 است؛ report کامل شامل جزئیات خصوصی است، نسخهٔ عمومی فقط metadata/شناسه/اعداد. پنج تست v5 پیکسل واقعی، شکل‌دهی مستقل کلمه/علامت، کنترل و reveal، guardآیکن و اصلاح فلش را می‌سنجند. `tests-v5-corrected.log` passed است؛ اولین تست kern mismatch را نگه دارید و به‌اشتباه passed ننامید.

کار اضافی لازم از کاربر فعلاً فقط منبع یکان بوم است؛ تصویر تولیدشده برای نوشتهٔ منو بهتر از خروجی قطعی فونت/IA نیست. اگر ترجمهٔ انسانی لازم شد فقط موارد flagged را با متن اصلیِ خصوصی، راهنمای لحن و واژه‌نامه در بستهٔ کوچک بدهید؛ کل بانک را دوباره به مدل نفرستید. ترجمه‌ها draft و humanapproved=0 باقی‌اند.

## ذخیره و حدود پذیرش

همهٔ مراحل در شاخهٔ codex/ootfa-progress ذخیره شوند؛ main عوض نشود. پایان هر گام: tasksE17،state/PROGRESS،checkpoint.py،resume.py--check،commit/push HEAD:codex/ootfa-progress،remoteSHA،bundle و رسید خصوصی. ROM/انگلیسی استخراجی/عکس کاربر/توکن دانلود واردGit نشوند. private backup محلی را با Drive اشتباه نگیرید. لینک‌های repo خصوصی بدون ورود404 و signed URL مدت‌دارند؛ توکن لینک در سند/رسید ذخیره نشود.

هنوز Android/Windows با نسخهٔ تازه، تمام بازی، بازبینی انسانی، چهرهٔ زلدا درFZ و A-Decide/B-Cancel تمام نشده‌اند. PAL باید۵۰Hz خود را حفظ کند؛ فعلاً این کارخانهUSA1.0 است. آمار fit به معنی تأیید اجرا یا ترجمهٔ انسانی نیست.

## ذخیرهٔ پیش از ساخت

مقایسهٔ نهایی kern0 روی۱۲۵پیام: Medium/Regular/RD-Medium هرکدام۱۲۵،SemiBold۱۲۴،AradMedium۱۲۱،VazirMedium/UI۱۱۶،EstedadSemiBold۱۱۴،EstedadMedium۱۱۲،Yekan۷۲ با۱۷نویسهٔ مفقود. ۲۶تست مرتبط شامل۵تست تازه،nativeآیکن/marker،choices وpruning گذشتند؛log:private/font-choice-20261104/targeted-checks.log.

اولین generate پیش از clone متوقف شد: تغییر نامِ factory به‌اشتباه مسیر ROMمحافظت‌شدهٔ قبلی را هم تغییر داده بود. فقط مسیر محافظت به v8-fontquality-a1 اصلی برگشت؛ هش/guard تضعیف نشد. log اولیه حفظ است؛ اجرای بعدی generate-v9-b2.log است. آرشیو prebuild با۶۹۱۳عضو تأیید و source3bfa5ac رویremote تأیید شد.

ادامهٔ generate-b2 پس از نصب پیام/۳۴UI به guardفریزextras برخورد کرد: prefixبایدoot-v6a2-cluster-v7- باشد. محافظ عوض نشد؛ کارخانه به مقصد تازهa2باهمینprefix رفت (کدواقعیv9). خروجی/recordشکستa1محفوظ است؛درخت پسازآرشیو/manifestکامل و تطبیق همهٔ فایل‌ها برایفضاevictمی‌شود. source/pathنشانهٔ موفقیت نیست.
