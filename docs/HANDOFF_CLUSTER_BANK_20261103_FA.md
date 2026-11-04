# ادامهٔ موتور علامت‌های ترکیبی و بانک کامل

**وضعیت نهایی این نوبت:** نمونهٔ v0.8-alpha1 ساخته، بازخوانی و بسته‌بندی شد.
ابتدا بخش «نتیجهٔ نهایی ۲۰۲۶-۱۱-۰۴» در انتهای این سند را بخوانید؛ بخش‌های
میانی گزارش تاریخیِ اجرا هستند و فرمانِ ساختِ انجام‌شده نباید دوباره اجرا شود.

این راهنما جای اقدام بعدیِ قدیمی «۱۹۸۹ ترجمهٔ باقی‌مانده» را می‌گیرد. روایت تاریخی
در HANDOFF_V08_A2_20261103_FA.md محفوظ است؛ a2 و تمام خروجی‌های قبلی ثابت‌اند.

## مبنا و اجازهٔ کار

کاربر پیشنهاد GPT6.1Sol/High و دو عامل پیاده‌سازی/بررسی مستقل برای موتور، fit کل
بانک و سپس نمونهٔ مستقل را با «انجام بده» تأیید کرد. تغییر موتور در ریپو Zelda
مجاز است. محدودیت قدیمی read-only در ریپو ترجمه، این کار مجاز را متوقف نمی‌کند.
حداکثر دو عامل همین کار را انجام می‌دهند؛ root ادغام/آزمون/ذخیره را برعهده دارد.

بانک کامل ۲۱۱۴ پیش‌نویس از ootfa-translation در commit
`bad2c83e0cd1699e5a65916bea12538435e13ca6` وارد شد:
`translations/cluster-bank-20261103/dialogue-fa-drafts.json`، SHA256
`b36633b56db2f6f6d1f1621acc1ea5e70f212a8307adc233d3f94ae863b8c731`.
بانک کامل است، پذیرش انسانی صفر است. ۱۹۹۳ پیام زبانی، ۱۱۴ کد، ۳ کنترل بدون متن
و ۴ پیام عدد/نشانه‌اند. pendingهای تاریخیِ ریپو ترجمه را دوباره وارد نکنید.
واژه‌نامه و لحن همان مرجع فریز helper-cb61ded3 است. ۳۵۶ برچسب UI بازبینی جدا دارد.

## پیاده‌سازی تازه؛ خروجی‌های قبلی ثابت

- `shaping_v3.py`: واحد پایه+علامت، اتصال زمینه‌ای و bidi روی کل خوشه؛ یک reveal.
- `font_profile_v3.py`: متن سالم می‌ماند؛ GPOS واقعی RAQM/HarfBuzz برای علامت‌ها.
  فرم منفرد باید از حرف منطقی رسم شود؛ alias نمایشی ممکن است anchor اشتباه داشته باشد.
- `stream_v5.py`: wire شش‌بایتی، حدود raw/decoded/cache ثابت. تفاوت مبدأ عمودی
  یک خوشه با سطر در `texture_shift_y` ثبت می‌شود؛ row = wireY + shiftY.
- `scripts/fit_cluster_bank.py`: ورودی کامل دارای هش، کنترل‌ها و sourcehash دقیق،
  normal/compact/dense، roundtrip و گزارش هر ID. خروجی فقط در private و مقصد تازه.
- `native/oot_v7/ootfa_v7_runtime.inc`: نسخهٔ تازه بر پایهٔ v6a2 با جدول signed-byte
  برای بازیابی سطر در GLYPH، بدون رشد ساختار Font/MessageContext/PlayState یا cache.
  نام‌های داخلی V6 عمداً برای سازگاری آداپترهای آزموده‌شده محفوظ‌اند؛ فایل و نسل جدید است.
  dedup اطلس باید بر اساس `(pixels, shiftY)` باشد، نه فقط پیکسل.

## وضعیت ثبت‌شدهٔ میانی

fit اولیه: `private/cluster-fit-20261103-a1/fit-report.json`، ۲۰۷۳ پذیرفته، ۴۱ رد؛
۱۳۷۱ normal، ۶۳۷ compact، ۶۵ dense، ۳۳۲۶ صفحه و ۱۴۲ صفحهٔ انتخاب.
فونت ۱۲px، ۳۲۴ سلول/۴۱۴۷۲ بایت + جدول سطر ۳۲۴ بایت با بازهٔ ‎-۱..۱.
این اعداد fit میزبان‌اند، نه شواهد اجرای بازی یا ساخت ROM.
دو رد 0300/088B پس‌زمینهٔ بدون متن‌اند؛ ۳۹ مورد دیگر نیاز به بررسی محدودیت جاگیری دارند.
عامل پیاده‌ساز اصلاحات زبانی را فقط در `fit-revisions.json` جدا می‌نویسد؛ بانک پین‌شده
عوض نمی‌شود و هیچ علامتی برای عبور از fit حذف نمی‌شود.
بررسی مستقل جای‌گذاری GPOS و خطای هم‌سطر نام/عدد را یافت؛ اصلاح میزبان انجام شده،
تست C جدول جدید هنوز در حال آماده‌سازی است. نتیجهٔ نهایی پایین همین سند تکمیل می‌شود.

## اقدام بعدی دقیق

۱. تست‌های cluster engine و قرارداد مستقل را اجرا و نتیجهٔ C native جدید را جمع کنید.
۲. fit اصلاحات را در مقصد تازه اجرا کنید:
`.venv/bin/python scripts/fit_cluster_bank.py --output private/cluster-fit-20261103-a2`
فایل `fit-revisions.json` اگر موجود باشد جداگانه validate و override می‌شود و هش دارد.
۳. همهٔ ردهای دارای متن را با معنای کامل و واژگان مصوب رفع کنید؛ دو پیام واقعاً بی‌متن
را انگلیسی باقی‌مانده نشمارید. از تغییر control/page/choice برای پنهان‌کردن overflow پرهیز کنید.
۴. فقط پس از fit و آزمون native، مولد/build تازه را بسازید؛ اسکریپت build فریز a2
را با عوض‌کردن هش‌ها دوباره استفاده نکنید. هنوز مولد/build v7 کامل نشده است.
۵. اطلس نسبت به a2 حدود ۱۰KB رشد می‌کند؛ arena واقعیِ بوت ۴MB را دوباره بسنجید.
بوت، نام، NAME، TIME، OCARINA، RTL/mark و ذخیره را در نمونهٔ مستقل بررسی کنید.
۶. Android/Windows و تأیید انسانی هنوز بازند؛ از fit یا Linux/Rice نتیجهٔ دستگاه نگیرید.

در هر مرحله: کارت E16، PROGRESS و PROJECT_STATE؛ checkpoint.py؛ resume.py --check؛
commit/push فقط `HEAD:codex/ootfa-progress`، کنترل SHA، bundle/رسید و آرشیو محلی خصوصی.
ROM، font/English استخراج‌شده، SRAM و عکس در Git وارد نشوند. نسخهٔ ارسال‌شده هنوز v0.7 است.

## به‌روزرسانی قطعی ۲۰۲۶-۱۱-۰۴: fit کامل پیش از ساخت

تمام22آزمون اولیهٔ میزبان/C گذشتند؛ سپس پروفایل11px وbearing+2 هم آزموده شدند.
خروجی اولیه12px با39اصلاح به2094رسید؛18متن هنوز بیش‌ازحدطولانی/بلند بودند.
پروفایل11px یک اطلس مشترک نگه می‌دارد (اطلس12+11دوگانه حافظه را زیاد می‌کرد).
با اصلاح0031توالیِ نگه‌داشتن/نشانه‌رفتن/رهاکردن حفظ شد؛00DD عبارت تکراریِ
نامربوط در قطعهٔ چرخاندن اهرم رفع شد.39اصلاح درفایل جدا باreview محفوظ است.

fit نهایی: `private/cluster-fit-20261104-a4/fit-report.json`،
SHA256 `7b9b0105cdda5217e6762e9312ef88bb9567c22dfb66c68ce0470f1e06faec05`.
2112نصب‌شدنی/3414صفحه/143انتخاب،1379normal+733compact،هیچdenseلازم‌نشد.
دو مورد0300/088Bبی‌متن‌اند؛هیچ پیام دارای متن درفهرستردنیست.324سلول41472B
+324Bجدولسطر باbearing0..2؛فونتVazirmatn11px/gamma0.8بدونscale،حدودقدیمثابت.
خلاصهٔ عمومی `review/cluster-full-bank-fit-20261104.json`؛فونتpreviewواقعاًدیدهشد.

مولد وbuild جدید `native/oot_v7/prepare.py` و `build.py` اضافه وfit-pins.json
مستقلثبتشد.اکنون پیش‌ساخت‌اند؛ابتداgenerate،سپسbuild/verify.این‌هافایل‌های
جدیدند،هش/guardساختفریزa2تغییرنکرد.دادهٔجدولسطرنیزازROMبایدexactبازخوانیشود.

فرمان بعدی:
`PYTHONPATH=src .venv/bin/python native/oot_v7/build.py --stage generate`
سپس باوضعیتgenerated-not-built:
`PYTHONPATH=src .venv/bin/python native/oot_v7/build.py --stage build`
درخت `private/builds/oot-v7-cluster-20261104` وROM `private/ootfa-v7-cluster-20261104.z64`.
قبلساختطولانیsourcecommit/pushشود؛پسازساخت4MBبوت وNAME/TIME/markراواقعاًببینید.
این مرحله هنوزROMیاپچجدیدتحویل‌نداده؛v07آخرینپچارسالی‌است.

## ساخت: اصلاح guardهای مسیر و سازگاری ابزار میزبان

اولینgenerateپیام‌ها/UI34راساختولیextrasقدیمیفقطprefixoot-v6a2راپذیرفت.
درنسخهٔدومextrasجداشدولیfont_bankقدیمیهمهمینprefixرامی‌خواهد؛اینguardها
نبایددرمنبعفریزعوضشوند.اکنونextrasجدیدفقطprefixجدید
`oot-v6a2-cluster-v7-`رااجازه‌می‌دهدکهباfont_bankفریزشدههمسازگاراست.
مقصدجاری `private/builds/oot-v6a2-cluster-v7-20261104-a3`؛خروجی/ROM/record
`private/ootfa-v7-cluster-20261104-a3-*`است.دوattemptقبلیشکست‌خورده‌اند؛
آن‌هادرprivate/checkpoints/cluster-v7-generation-failures-20261104باmanifest
تمام‌فایل‌هاومقایسهٔهش/لینکآرشیوشدندوبعدفقطدرخت‌هایجدیدناموفقبرایفضاآزادشدند.
هیچbaseline/a2قدیمی حذف/تغییرنکرد.

کتابخانهٔبازیابی‌شدهٔlibn64texconvبا-march=nativeرویCPUدیگرساختهشدهوباعث
SIGILLتستپایتونشد.درcloneجدیدفقطآنکتابخانهبا-march=x86-64ازهمانsource
بازسازی،argv/قبلوبعدSHAثبتودرgenerated_snapshotفریزمی‌شود؛pristineدست‌نخورده.
یکاجرایfullsuiteبامسیردهیفقطCDLLهمینکتابخانهبهportableازهمانsource:
221آزمون/0خطا/0شکست/0skipگذشتند؛رسید
`private/reviews/cluster-main-tests-portable-20261104.json`.
باینریportableمستقل `private/tools/portable-n64texconv-20261104.so`نیزمحفوظاست.

مرحلهٔsource/fitقبلیcommit178184cرویremoteتأییدشد؛bundleو8544فایلشاهددر
private/checkpoints/cluster-fit-source-20261104،همهٔmemberهاباSHAخواندهشدند.
بعدازgenerateموفق،source/manifest/recordراcheckpointکنیدوسپسbuildجاریرااجراکنید؛
هرگزباpatchکردنrecord/hashguardساختگذشتهراموفقجلوهندهید.

## نتیجهٔ نهایی ۲۰۲۶-۱۱-۰۴ — مرجع ادامه

نمونهٔ alpha1 اکنون آمادهٔ آزمون کاربر است. ZIP و راهنما در
`patches/ootfa-cluster-v0.8-alpha1.zip` و `docs/USER_TEST_CLUSTER_V08_FA.md`.
وضعیت کوتاه عمومی: `docs/CLUSTER_V08_ALPHA1_STATUS_FA.md`.

ساخت `private/builds/oot-v6a2-cluster-v7-20261104-a3`، رکورد
`private/ootfa-v7-cluster-20261104-a3-build.json` باوضعیت
`built-all-selected-streams-verified-awaiting-gameplay` است؛ این برچسب مرحلهٔ
پایپلاین، شواهد محدود مشاهدهٔ بعدی را نفی نمی‌کند. ROM دقیق:
`private/ootfa-v7-cluster-20261104-a3.z64`، حجم33882112، SHA256
`dab93bfda322f99bc3bad05e37db3a324ec99f6f10e6e304533db94d4a4a01d9`،
CRC6105 `2F225EFA/FAB9BEED`.

همهٔ2112stream،3414صفحه،143انتخاب وتمام جدول‌ها، ازجمله جدول سطر324بایتی،
ازROMبازخوانی شدند؛34رابط قبلی+286بافت تازه و15بافت عنوان/نام نیزتطبیق یافتند.
2111streamبااصل فرق دارد؛086FفقطNEWLINE/OCARINA/ENDاست ویکسان‌بودنش درست است.
0300/088BدوBACKGROUNDبدونمتن‌اند.114کدداخلی را ناتمام‌ترجمه نشمارید.

نسخهٔ ZIP حدود2.08MiB است و فقطsample.bps،manifest.jsonوراهنمای فارسی دارد.
ZIP SHA `dee453c250411f108ddbc9ba850ed3304ab229c62fe20b244e20d5238db4fb97`؛
BPS SHA `d12dc1f8388ed612a11a5372323ac0489f77c5e3d18e34b247a77a25550322c8`.
BPSمستقل دقیقاًROMرامی‌سازد، ورودی اشتباه رد وتمامmemberهایZIPبازخوانی شدند.
اصلUSA1.0باMD5 `5bd1fe107bf8106b2ab6650abecd54d6` لازم است؛PALپچجدا می‌خواهد.

233آزمون دردو اجرا گذشتند:221main و12extras. نام/عدد،خوشه،GPOS،ink،
عدم‌تغییرwireبدونعلامت،C99/ASan/UBSan درآن‌هاست. ابزارstockconverterبازیابی‌شده
ازCPUدیگرSIGILLمی‌داد؛همانsourceبا-march=x86-64درcloneجدیدبازسازی شد.
علاوهبر.so،libn64texconv.aوباینری‌هایbuild_from_png/build_jfifهم بایدportableباشند.
رسیددقیق`private/ootfa-v7-cluster-20261104-a3-portable-static-tools.json`،
و`host_tool_repairs`دررکوردساخت است. این تعمیر فقط ابزار میزبان بود؛ هیچsnapshot
یاMIPS/sourceguardعوضنشد. برایبازتولیدتازه پسازgenerate وقبلbuild:

```bash
make -C private/builds/<fresh-tree>/tools/assets/n64texconv BUILD_DIR=build-portable-v7 ARCHFLAGS=-march=x86-64 libn64texconv.a
make -C private/builds/<fresh-tree>/tools/assets/build_from_png -B
make -C private/builds/<fresh-tree>/tools/assets/build_jfif -B
```

برای تستبدونتغییرpristine یاassertionها:
`.venv/bin/python scripts/test_with_portable_converter.py --library private/tools/portable-n64texconv-20261104.so --receipt private/reviews/<fresh-name>.json`
با`--module test_native_cluster_extras`فقط12آزمونextrasاجرامی‌شوند.

شاهد اجرا: `private/emulator/v7-cluster-runtime-20261104.json`. بوت300/800،
عنوان فارسی،کیبورد فارسی،بازکردن سردslot2بانام قبلیِ متصلظک،ورودداستان و
صفحات آغازازجمله«سایهٔ»دیده شدند. runموفق
`private/emulator/runs/v7-cluster-reopen-20261104-b2` است؛input1300Start،
2100down،2500A،3000A وبعدAهای4500..9500باclockframes.
traceمتصل بهROM/mapجاری IDs1099/109A/109D/109E/109Fرا ثبت کرد و هیچ
تزریق صحنه/موقعیتی نبود. runاولcoldreopen زمان‌بندی اشتباه داشت وبهخانهٔخالی1
رفت؛شاهد موفق محسوبش نکنید. SRAMاصلِa2فقطکپی شد وbyte-identicalماند.

محدودیت‌ها: همهٔصفحاتجداگانه تصویرندارند؛TIME/OCARINA/همهٔانتخاب‌هایجدید،
ذخیرهٔپیشرفت/کپی/پاک،صدا،پیمایشکامل وAndroid/Windowsهنوزپذیرش ندارند.
A-Decide/B-Cancelانگلیسیاست؛مثلث‌هایسیاه/خاکستریآغازمقایسهٔکنترل‌شده می‌خواهند.
رفعسیاهیچهرهٔزلدادرFZاثباتنشده؛با«اصلاحقطعیپچ»اشتباه نشود.

### قدم بعدی؛ ساخت حاضر را تکرار نکنید

۱. sourceهایshaping_v3/font_profile_v3/stream_v5،native/oot_v7،بانک/39اصلاح
وپچalpha1 را اکنون فریز بدانید؛تغییرشانguardساختقابل‌بازتولیدرا خرابمی‌کند.
برای بهینه‌سازی/اصلاح بعدی ازنسخه/مسیرجدید استفادهکنید؛a2وalpha1هممحفوظ‌اند.
۲. فقط197سلول از324درstreamهای نهایی استفاده شده‌اند. نسخهٔبعدی می‌تواند
127سلولِغیرمصرفی (16256بایتبافت) راپسازfitحذفکند؛هرglyphباindexجدید
بایدهمان128بایت،shiftY،advance/ink وکنترل/revealرا حفظکند. نگاشت معکوس،
wiredecoded واقعی وNAME/NUM/OCARINA بایدآزموده شوند؛صفرکردنسلول‌هاصرفه‌جویی نیست.
این بهینه‌سازی هنوز پیاده نشده و صرفاً قدم بعدی است.
۳. نقشهٔلینک staticresidentرشد10848بایتی نسبتa2نشان می‌دهد؛BSSدقیقاً
107184بایتثابت است. arenaپویایpeakاندازه‌گیری نشده؛پسازcompaction با4MB و
صحنهٔ شلوغ بسنجید. صرفبوتعنوان یاreadback جای آزمونگیم‌پلی نیست.
۴. خانواده‌هایTIME(5078/71B1/0219...)وOCARINA086D..087Cرا ازactorواقعی
درROMبعدی بررسی کنید؛fixtureهایv07درسورسprivateموجودندولیآدرسmapجدیدلازم است.
۵. بازخوردکاربررویA02s/M64PlusFZوWindows،خوانایی11px،عبارت‌هایhelper،نام/ذخیره
وچهرهٔزلداراجمعکنید؛نامه/لحن‌های81شخصیتراانسانی‌تأییدشده اعلام نکنید.

کپی کامل خصوصیِ ساخت/خروجی/ROM/fit/شواهدنهایی:
`private/checkpoints/v7-cluster-alpha1-20261104/`؛رسیدوmanifestمرجع هش/پوشش‌اند.
پشتیبان منبع/fitقبلیدرcluster-fit-source-20261104 ودوattemptناموفقدر
cluster-v7-generation-failures-20261104محفوظ‌اند. آرشیوهایخصوصی محلی‌اند؛
GitHubفقطsource/ترجمهٔفارسی/پچ/راهنمارانگه می‌دارد. Driveدراینمحیطابزار ندارد.
پسازمرحلهٔبعدهم checkpoint.py/resume.py--check،commit/pushفقطشاخهٔprogress،
SHAراه‌دور وbundle/receiptراثبتکنید. اگرقطعشد،state/راهنماجایحافظهٔچتاست.

### بازسازی فقط اگر دادهٔ خصوصی گم شده باشد

ابتدا آرشیوِ دارای receipt را بازیابی کنید. اگر فقط fit غایب بود و مقصد وجود نداشت:
`.venv/bin/python scripts/fit_cluster_bank.py --font-size 11 --output private/cluster-fit-20261104-a4`
هش کامل fit باید همان7b9b0105…ec05باشد. generate/build تکمیل‌شده را روی
درخت فعلی دوباره اجرا نکنید؛ صرفاً `--stage verify` برای راستی‌آزمایی مستقل موجود است.
اگر خود درخت هم غایب است، از آرشیو کامل استفاده کنید؛ برای آزمایش تازه مقصد و
نسخهٔ مستقل لازم است و guardهای ساخت alpha1 نباید برای عبور تغییر کنند.

آرشیو نهایی واقعاً تکمیل وتمام82532memberباSHAیاsymlinkهدفِلفظیخواندهشدند:
729672560بایت، SHA256
`644ca5269e7e3f24e13200eaa56ffb32d9e95cdde7dabf0c31f2fb2d65f21ce1`.
رسیدآرشیو`archive-receipt.json` وپسازcommit، رسیدمنبع/remote در
`push-receipt.json`همینپوشه authoritativeهستند.
