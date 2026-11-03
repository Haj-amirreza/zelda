> **به‌روزرسانی قطعی:** a2 ساخته و بوت/نام محدود آن مشاهده شد؛ درخواست تازه بازترجمهٔ helper است. ابتدا [راهنمای جاری](HANDOFF_V08_A2_20261103_FA.md) را بخوانید. متن زیر تاریخچهٔ پیش از این نتیجه است.

> **ادامهٔ قطعی پس از ذخیرهٔ آخر:** source بهینه آماده است؛ 30nativea2+10titlev2+5namev2 passed.
> اولین generatea2 به‌دلیل ناهماهنگی نام مقصد با guard متوقف شد؛ helper به مقصد صحیح
> `private/builds/oot-v6a2-sample-20261103` و خروجی `private/ootfa-v6-sample-20261103-a2.z64`
> اصلاح شد. تلاش قبلی با record/درخت/خروجی20261102-a2 عیناً حفظ شد؛ دوباره استفاده نشود.
> هدف جدید، فونت نام lazy و actorعنوان بدون Font بلااستفاده را هر دو دارد. اصل Font/Actor ABI ثابت،
> اندازهٔ actorعنوان واقعی400 و صرفه‌جویی57736بایت است. هنوز ROM قابل‌تحویلv0.8 نداریم.
> اکنون generatedمرحلهٔ تازه بررسی شود؛ اگرgenerated-not-built، تنها `--stage build` را اجرا کنید.
> آخرین قابل‌تحویلv0.7 است. پس از build/readback، boot+heap4MB ونام/ذخیره/ساعت/ساز باید واقعاً دیده شوند.

> آخرین زیرمرحله: namev2 و titlev2 و extras آماده و source ثابت‌اند؛ Root به ساخت a2 می‌رود.
> titlev2 فونت بلااستفادهٔ عنوان را حذف می‌کند: actor واقعی retail از58136به400بایت،
> صرفه‌جویی57736؛ مقدار416 متعلق به حدس مبتنی برکامنتDEBUG بود و صحیح نیست.
> Namev2 ازmain24400 وازnameset24064بایت کم می‌کند. Hostقابل‌قبول است؛ بوت/heap هنوز آزمون نشده.
> baselinePAL1.1 بایت‌به‌بایت matched شد؛ foundation فقط2091draft را می‌بندد،23اختلاف کنترل و5متن
> نیازمند بررسی‌اند؛ PALفارسی ساخته نشده. کاربر16٪سهمیه باقی اعلام کرد؛ حفظ/تحویل ادامه اولویت دارد.

# ادامهٔ v0.8؛ علت OOM معلوم، backend کم‌مصرف در حال ساخت

آخرین نسخهٔ تحویلی و قابل‌استفاده **v0.7** است. درخواست‌های تکراری کاربر، ادامهٔ
همین هدف‌اند: RTL/فارسی روان، نام فارسی، فونت، عنوان/منو/دکمه، ساعت/ساز، رفع باگ
صورت و پچ‌های چند منطقه. کاربر صریحاً **حفظ USA60Hz و PAL50Hz** را انتخاب کرد؛
تبدیل PAL به خروجی USA مجازِ انتخاب‌شده نیست. بهبودهای اختیاری پروژه‌های دیگر پیش
از ادغام به تأیید مشخص کاربر نیاز دارند؛ رفع باگ گزارش‌شده و کارهای اصلی مجازند.

## حقیقت فعلی؛ خروجی اول v0.8 تحویل داده نشود

سورس یکپارچه در b440e73 شاخهٔ codex/ootfa-progress ذخیره شد. ساخت مستقل اول:
`private/ootfa-v6-sample-20261102.z64`، SHA256
`bf425db2d30e7e3b727a7830924f6afb57a97cb85e8c73ae0ff1fbf837bd4feb`،
33,882,112بایت، CRC6105=`138F941A / 05F73C1F`.
2112پیام/3414صفحه،143صفحهٔ انتخاب،245glyph/31360بایت اطلس؛ همهٔ streamها،
native tables،34UI قبلی،286بافت UI تازه، عنوان و نام از ROM بازخوانی شدند.
862DMA برابر و577بخش با relocation دقیق بررسی شدند؛ کل code/FileChoose/EnMag
با ELF نهایی برابر بود.197main/26v6/6نام/9عنوان بدونskip گذشتند. این‌ها موفقیت
**ساخت/داده** هستند؛ بازی در صحنهٔ عنوان به علت کمبود heap fault می‌کند.
هیچ BPS/ZIPv0.8 ساخته یا منتشر نشده است. اصل‌ها و v0.7 ثابت‌اند.

Nintendo logo در diagnostic@frame60 دیده شد؛ graph در حدود232VI در نخستین صحنهٔ
اسب عنوان fault می‌کند. گزارش اولیهٔ «هیچ VI از آغاز نبود» با این شاهد تصحیح شد.
4MB و8MB و cached-interpreter نتیجهٔ قابل‌پذیرش ندادند؛ فعال‌کردن8MB به‌تنهایی راه‌حل نیست.

## علت قطعی مانع اجرا

گزارش فقط‌خواندنی:
`private/reviews/v08-blackboot-debug-20261102/report.json`
SHA256=`7ecf3ee7ead0e588e61aa1deb55b261e778af63fc8b1e013fb226f7d7ebf676d`.
Graph thread4 درSkin_Init+0x104 با BadVAddr0 fault دارد. اسکلت صحیح gEponaSkel
و47limb است؛ درخواست47×12=564بایت از ZeldaArena، NULL برمی‌گرداند و کد retail
بدون ASSERT به NULL می‌نویسد. v6arena=173584/free0؛ v7تحویلی=211472/free29040.
کاهش37888بایت دقیقاً از رشد داده/کد ثابت آمده است. retailSysCfb در حالت عادی
سقف4MB را حتی با ExpansionPak حفظ می‌کند. خطا واقعی OOM است؛ نه خرابی فایل فونت
یا زمان‌بندی کلیک‌های کیبورد. در diagnostic هیچ حافظهٔ مهمان نوشته نشد.

## اصلاح در جریان؛ نسخهٔ جدا

`native/oot_v6/`، `native/persian_name_v1/` و خروجی bf425… به‌عنوان شاهد شکست حفظ
می‌شوند. منبع تلاش تازه در **native/oot_v6a2/** و **native/persian_name_v2/** است؛
APIهای موتور هنوز OotfaV6 هستند و قالب wire تغییر نکرده. مقصد برنامه‌ریزی‌شده
`private/builds/oot-v6-sample-20261102-a2` و خروجی هم‌نام ootfa-v6…-a2 است؛ هنوز
این تلاش generate/build نشده است. helperهای a2 در حال یکپارچه‌سازی‌اند؛ به نسخهٔ
copiedREADME یا status قبلی برای فرض آماده‌بودن اعتماد نکنید.

backendنامv2،24KB اطلس نام را از کد resident بیرون می‌برد و آن را به انتهای
نسخهٔ **uncompressed nes_font_static DMA21** اضافه می‌کند. طول درست فونت اصلی
**17792بایت =139×128 =0x4580** است؛ حدس قبلی144سلول/0x4800 اشتباه بود.
تمام17792بایت اصلی بی‌تغییر، بعد دقیقاً24064بایت اطلس؛ مجموع41856، بدون padding.
هر glyph نام با DMA128بایت در cache موجودFont.charTexBuf بار می‌شود؛ بنابراین
v2برخلافv1،1..8سلول cache مصرف می‌کند. guardمعمول8NAME، شمار compiler،decoder
و draw باید هماهنگ باشند. هیچ scratch24KB جدید ساخته نشود.

FileChoose اطلس را میان choose/nameset یک‌بار مشترک تعریف می‌کند؛ code دیگر کپی
اطلس ندارد. حفظ نشانگرF0/نام‌های قدیمی، قالب8بایت، شکل‌دهی، bounds و ذخیره الزامی‌اند.
actual17792prefix/24064tail وuncompressed بودن باید از ROM نهایی اثبات شود.
منابع تولیدی جدید و unitها هنوز در جریان‌اند؛ source قبل از build طولانی حفظ شود.

تقسیم کار جاری: عامل نام،v2generator/core/message/fileSelect/tests؛ عامل UI فقط
native/oot_v6a2/extras.py وtest_extras.py با هش نهاییv2/تطبیق ELF/فونت؛ root فقط
build.py/prepare.py/runtime/ادغام/ROM/شواهد. عامل ممیزی اکنون baselinePAL می‌سازد.
هیچ‌کدام نباید v1 یا failedv6 را بازنویسی کنند.

## آنچه دوباره انجام نشود

- fit موفق `private/ootfa-v6-fit-20261101-a1-generated/manifest.json`:
  SHA256=`fa0df7340741aa99af8286881d90b1feb15cbb9f3527bb468cf3584008f064c6`؛
  IDSHA=`b54f4efb7f2c6a87ce8841fbf82f54ef1689823869b6cf8c3b59f7c2fe6a179c`.
 55پیام عدد/ساز افزوده، هیچ2057ID قبلی حذف نشده. دوBACKGROUND0300/088B صفر متن
 حرفی دارند. قالب sourceکنترل و مرز صفحه، جز همان blankNEWLINE قبلی507B، حفظ است.
 اگر compiler/gamma/چیدمان/ترجمه تغییر نکند، نسخهٔ کم‌مصرف باید همین fit را حفظ کند.
- candidate UI: private/ui-v08-expanded-a2،284label/286texture، manifest
  a458da4897babf55a83a50fdefdd48dcbf6f07d1ed99df188731749f0746253f.
 چهار عنوان سنگی pause، position8px وplaceholderخالی صریحاً پوشش داده نشده‌اند.
- عنوان: private/title-v08-ready-r2،manifest
 6ed1039545aa12ccc7b7369bf6d657661f5c2a89e003e161954a5a12e559df12؛ plaque فارسی
 مرکز سپر را می‌پوشاند و فقط هنر بیرونی ثابت است. preview شاهد emulator نیست.
- font_profile_v2،12ppem/gamma0.8،حریم/advance ثابت. ی متن‌های فعلی با HB درست بود؛
 تبدیلى/ي/ك و glyphۀ و شکل‌دهی نام نسخه‌دار اصلاح شدند.44draftv0.7 دوباره اعمال نشوند.
- handlerهای عدد واقعی با109مقدار×4مرز و36malformed درC99/ASan بررسی شدند؛
 OCARINA فقط16header086D..087C،جوهر16px پیش ازstaff،handlerاصلی حفظ است.

## باگ صورت و منطقه‌ها

گزارش `docs/ZELDA_FACE_V07_AUDIT_FA.md`: صحنهٔ ملاقات از **En_Zl4/object_zl4**
است، نه فقطZl1 که ممیزی اولیه بررسی کرده بود. object_zl4 درbase/v07 تمام118304بایت
برابر و639relocation بازیگر دقیق است. A/Bهمانcourtyard/Rice4MB به702E/702F/7030/7032
رسید؛ صورت دراصل وv0.7 طبیعی و متنv0.7 فارسی است. گزارش:
`private/emulator/zelda-face-ab-20261102/validation.json`،
SHA89b8414fa53e516fbf32c1e4a2f3af41e119215110485bd52f2b356e25cbd495.
70FFدرrunمحدود دیده نشده. گزارش FZissue907 مشابه است؛ کاربر فقط «پیش‌فرض» گفت،
نام دقیق افزونه هنوز نامعلوم. FZتنظیم هرROM را باMD5 جدا نگه می‌دارد؛ A/B باید صریحاً
پروفایل یکسان داشته باشد. FZfix یا رفع همهٔ گرافیک را ادعا نکنید؛ کد شخص ثالث وارد نشده.

تنها پایه‌های موجودِ تأییدشده USA1.0 وPAL1.1 هستند؛ USA1.1/1.2 در53فایل پیدا نشدند.
مطالب RARقدیمی تاریخی‌اند و archiveفعلی غایب است. برنامهMULTI_BASE_PLAN_FA و inventory
خصوصی را بخوانید. baselinePAL مستقل درprivate/builds/oot-pal11-reference-20261102
باVERSION=pal-1.1 REGION=EU COMPARE=1 NON_MATCHING=0 درحالsetup/extract است؛ نتیجهٔ
matchingهنوز اعلام نشده. native/pal_baseline_v1/ وdocs/PAL11_BASELINE_FA مرجع‌اند.

## نخستین اقدام بعدی

وضعیت عامل‌های v2/extras/PAL را بگیر؛ sourceکاملv2 وAPIcache/DMA را مرور و تست کن.
Root باید helper_a2 را برای NAMEv2، fonteappendمجاز و snapshotجدید ادغام کند؛ نسخهٔ
اول unsafefontunchangedguard و انتظار2اطلسFileChoose/1code باید به اثبات جدید1/0 و
فونت افزوده تبدیل شوند. پس از hostchecks/pin/commit، generate/build/verify درمقصد
کاملاً تازه، بعد boot+heapfree4MB/ورودعلی/NAME/ذخیره+reload+کپی/ساعت/ساز/UI واقعی.
تا مشاهدهٔ قابل‌قبول پچ تازه نساز. همهٔ شکست‌ها حفظ و next_action دقیق ثبت شوند.
