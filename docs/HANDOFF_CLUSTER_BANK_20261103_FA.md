# ادامهٔ موتور علامت‌های ترکیبی و بانک کامل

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
