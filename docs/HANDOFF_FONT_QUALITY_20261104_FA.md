# ادامهٔ فونت خواناتر و اصلاح آیکن‌های ساز

## وضعیت جاری: پیش از ساخت نسخهٔ تازه

کاربر پس از alpha1 گفت فونت۱۱px واضح نیست و خواست کیفیت بدون شکستن محدودیت N64
بهبود یابد. بررسی کلی ساعت/سرباز/ساز نیز درخواست جاری است. alpha1، تمام منبع‌های
فریز آن و پچ قبلی ثابت‌اند. این سند از این مرحله مرجع اول است.

## نتیجهٔ ممیزی واقعی alpha1

- هر۱۰پیام TIME در ROM فارسی نصب و منطبق‌اند. صحنهٔ واقعی سرباز روز `5063`
  با ساعت10:00 و شب `5066/5067` با22:31 و صفحهٔ آرامستان فارسی دیده شدند؛
  وارونگی ساعت یا خروج متن دیده نشد. آزمون، صحنه/موقعیت و SRAM کپی‌شدهٔ آزمایشی
  داشت؛ پیمایش عادی یا دستگاه Android محسوب نمی‌شود.
- گزارش: `private/reviews/alpha1-time-audit-20261104/runtime-result.json`.
- باگ واقعی در `086D`: متن فارسی هست ولی آیکن‌های A/C خالی می‌شوند. تابع اصلی
  `Message_StartOcarinaImpl` پس از decode در MEMORY_GAME، اولین۴۸ خانهٔ cache را
  با SPACE پاک می‌کند. متن resident می‌ماند و آیکن cache ناپدید می‌شود.
- گزارش/تصویر: `private/reviews/alpha1-music-audit-20261104/runtime-audit-and-new-fix.json`،
  `private/emulator/runs/alpha1-music-memory-b3/screenshots/` فریم7750/7850.
- freeplay086E عمداً سرصفحه ندارد؛ نوع0x63 را به‌اشتباه bug نشمارید.

## تغییر نسخهٔ تازه؛ هنوز ROM تازه نیست

`font_profile_v4.py`: وزیرمتن SemiBold600 از tagv33.003، با اندازهٔ واقعی۱۲px،
بدون کشیدگی تصویر یا بریدگی؛ gamma0.9. وزن/هش دقیق در metadata است. همهٔ سلول‌ها،
حتی حروف عادی، bearingعمودی signed دارند؛ بازهٔ واقعی ‎-۲..۱ است. شِیپِرv3 وwirev5
و ABI ثابت‌اند. پنج آزمون با پیکسل واقعی و GPOS مستقل HarfBuzz گذشتند؛ پوشش جوهر
در پنج عبارت حدود1.55برابرِ11Regular قبلی شد. SemiBold.ttf و OFL در assets/fonts است.

`scripts/fit_font_quality.py`: سه نامزد۱۲Bold/۱۱Bold/۱۱Regular را جدا امتحان می‌کند؛
فقط سلول‌های مصرف‌شده را با کلید `(I4pixels, shiftY)` نگه می‌دارد و شاخص‌ها را
با اثبات پیکسل/bearing بازنویسی می‌کند. کل بانک از alpha1 است؛ یک اصلاح «نوای ما»
در10BE و۷اصلاح هم‌معنی برای جاگیری در `translations/font-quality-20261104/` اضافه شد.
نام‌ها، قطعه‌ها، کنترل و صداهای مصوب helper عوض نشدند؛ همه draft هستند.

fitنهاییb2: `private/font-quality-fit-20261104-b2/fit-report.json`، SHA256
`44c0aa94064f31c9ae4059402ad2aa96ed132dd92d1cfcf9c692d70598edb048`.
2112پیام/3414صفحه/143انتخاب؛2052پیام Bold12 و60پیام متراکم Bold11؛ هیچ Regular
مصرف نمی‌شود. اطلس۳۲۹سلول/42112بایت، فقط640بایت بیشتر از alpha1؛ سه سلول آن
آیکن‌های اصلی A/B/C هستند و جدول۱۲تایی۲۴بایت است. رد فقط0300/088Bبی‌متن است.

`native/oot_v8_font/ootfa_v8_runtime.inc` آیکن‌های سرصفحه را از نسخهٔ دقیق stock
داخل اطلس resident می‌خواند؛ allocation/decoded/cachecount و رفتار عادی باقی است.
همان فیلد glyph استفاده شده، بافر/ABI بزرگ نشده. سه آزمون شامل کنترل منفی v7،
پاک‌شدن cache، پیکسل واقعی و ASan/UBSan گذشتند؛ آزمون ROM بعد از ساخت لازم است.

`native/oot_v8_font/prepare.py` و `build.py` نسخه‌های مستقل‌اند. مولد برای تک‌تک
پیام‌ها دوباره از نویسهٔ مصوب و فونت انتخابی compile می‌کند و wire پس از نگاشت را
تطبیق می‌دهد. همهٔ پیکسل‌ها، shift، آیکن و مصرف‌شدن تمام شاخص‌ها چک می‌شود.
ابزارهای میزبان .so/.a/build_from_png/build_jfif پیش از make قابل‌حمل ساخته می‌شوند.

## قدم بعدی دقیق

۱. بازبینی مستقلِ driver/pruning و آزمون‌های جدید را جمع کنید؛ فایل‌های عاملان
نباید هم‌زمان ویرایش شوند. root مالک driver/prepare/build است؛ عامل فونت مالکv4
و۵تست، عامل ساز مالک runtimeجدید و۳تست است؛ این‌ها اکنون ذخیره و پایدارند.
۲. source را قبل از ساخت طولانی commit/push کنید؛ سپس:

```bash
PYTHONPATH=src .venv/bin/python native/oot_v8_font/build.py --stage generate
PYTHONPATH=src .venv/bin/python native/oot_v8_font/build.py --stage build
```

مقصد: `private/builds/oot-v6a2-cluster-v7-fontquality-20261104-a1`؛ ROM و record:
`private/ootfa-v8-fontquality-20261104-a1.*`؛ تولید:
`private/ootfa-v8-fontquality-20261104-a1-generated/`.
prefix قدیمی در نام درخت فقط برای guard فریز font_bank است؛ نسخهٔ کد تازهv8 است.

۳. readbackتمام۲۱۱۲پیام/فونت/جدول آیکن/CRC، سپس boot۴MB و صحنهٔ همان b3ساز را
با mapجدید ببینید؛ آیکن‌ها باید واقعاً دیده شوند و متن Bold12 روی staff نیفتد.
سرباز22:31/5067 و آغاز بازی را نیز با فونت تازه در4MB بررسی کنید.
۴. فقط پس از این موارد پچ آزمایشی alpha2 و راهنمای جدید بسازید؛ alpha1 را overwrite
نکنید. کیفیت را در تصویر native بررسی کنید؛ Android/Windows هنوز نیاز به کاربر دارد.
۵. چهرهٔ زلدا/FZ، A-Decide/B-Cancel انگلیسی، arenaپویایpeak، تمام‌پلی‌ترو و پذیرش
انسانی همچنان بازند؛ آن‌ها را به‌خاطر این اصلاح‌ها passed اعلام نکنید.

## ذخیره و دانلود

درخت استخراج‌شدهٔ alpha1 برای آزادکردن۲GB پاک شد، **پس از تأیید آرشیو کامل**
۸۲۵۳۲فایلی با SHA644ca526…21ce1 در `private/checkpoints/v7-cluster-alpha1-20261104/`.
ROM/fit/generated/شواهد alpha1 دست‌نخورده‌اند. map نیز در
`private/font-quality-20261104/alpha1.map` محفوظ است. در صورت نیاز archive را restore
کنید؛ ساخت alpha1 را از صفر تکرار نکنید.

لینک خام GitHub بدون مجوز404 است؛ repoخصوصی است، فایل/commitواقعاًوجوددارد.
GitHubContents API مجاز، download_url موقت می‌دهد که با HTTP200 و SHAZIP واقعی
آزموده شد؛ لینک مدت‌دار را در source/publicdocs/رسیدها ذخیره نکنید. ابزار Drive
اینجا وجود ندارد. لینک صفحهٔ فایل فقط برای حساب دارای دسترسی است.

هر مرحله: taskE17 و state/PROGRESS، checkpoint.py، resume.py--check، commit/push فقط
`HEAD:codex/ootfa-progress`، remoteSHA، bundle و رسید و آرشیو خصوصی دارای manifest.

## به‌روزرسانی پیش از ساخت نهایی a2

اولینROMفونت ساخته/بازخوانی شد:SHA dd06804b…56d5ec وCRC2EC3601A/F2B412F9.
۲۴۶آزمون گذشتند؛ آیکن A/Cدر086D و12Bold واقعاً دیده شدند. ولی نمونهٔgraveyard
با12Bold آشکار کرد مربع آبی پایان، سه پیکسل دُم «ن» در «خاندان» را می‌پوشاند؛
این هم‌پوشانی درalpha1نبود. موقعیت stock برابرY+59 ولی جوهر تاY+64 می‌رسید.
گزارش دقیق:`private/reviews/fontquality-time-20261104/end-marker-overlap.json`.
اینROMاول را برای انتشار آماده ندانید. از درخت فقطmapکپی شد وپسازآرشیو کامل
79915عضوی باSHA f4c04d1bbab712eb38c4b6b3560b64a34398bb8b1f83654339906027651dd8ac
زیرprivate/checkpoints/v8-font-first-build-20261104،نسخهٔاستخراج‌شده برایفضا آزاد شد.

اصلاح مستقل اکنون در `native/oot_v8_font_a2/` است. runtimeهمانv8+تابع
OotfaV8_EndIconY؛ فقط برایمتن activecompact/denseبدونانتخاب/سرصفحهٔساز،نشانگر
بهY+TopInset+Height+2منتقل می‌شود. برایبالا/وسط/پایین38/90/142نشانگر104/156/208
است. اگرنشانه ازscissor224بیرون بیفتد،رفتارstockحفظمی‌شود؛انتخاب‌هاوسازعوضنشدند.
مولد دقیقاًدو callsiteR_TEXTBOX_END_* را عوض می‌کند،نهخود تابعِزودترتعریف‌شده
و نه callsiteهای textPosانتخاب. دوآزمونC99/ASan/UBSanگذشتند.

قدم بعدی **اکنون**:
`PYTHONPATH=src .venv/bin/python native/oot_v8_font_a2/build.py --stage generate`
سپس `--stage build`. درخت:
`private/builds/oot-v6a2-cluster-v7-fontquality-20261104-a2`،ROM/رکورد/خروجی:
`private/ootfa-v8-fontquality-20261104-a2*`. fitو پیکسل/واژه‌هایb2دست‌نخورده‌اند.
پسازbuild،همان22:31/5067graveyardرامجدداًببینید؛نشانگربایدکاملاًزیربادنهباشد.
سپس086Dآیکن وboot/آغاز4MBرا راستی‌آزمایی کنید؛فقطبعدپچalpha2درمقصدتازه بسازید.
تست جدیدpruning در `tests/test_font_quality_pruning.py` پنج‌مورد مستقل دارد.
runnerتست بهROOTدرsys.pathنیازداشت؛اولیناجرایfullsuiteیکخطایimportداشت،
بااصلاحمسیر،246تستبدونخطاگذشتند؛هیچ assertionتضعیفنشد.
