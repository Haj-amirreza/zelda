# ادامهٔ کم‌مصرف پروژه — نسخهٔ فونت آماده است

## وضعیت قطعی

مرحلهٔ فونت پایان یافته؛ **ساخت/ترجمه/مقایسه را تکرار نکنید**. نسخهٔ قابل‌پچ **v0.8-alpha2** در `patches/ootfa-cluster-v0.8-alpha2.zip` است؛ راهنمای نصب: [USER_TEST_FONT_QUALITY_V08_FA.md](USER_TEST_FONT_QUALITY_V08_FA.md). ZIP2232665بایت،SHA477cc7b24c740af33fd55d2bf5514bc676c09fc77323f43adfcd575bed5b895b.

ROM خصوصی: `private/ootfa-v9-fontchoice-20261104-a2.z64`،33882112بایت،SHAe571025da03d88556732f9d32a8ad20e874dfccbe1ac23451c31679153b7447a،CRC6105:293FE0F8/462631D4. فقطUSA1.0؛ PALباید۵۰Hzخودش را حفظ کند و پچ آن هنوز ساخته نشده است.

## آنچه انجام شد

- مقایسهٔ۱۲فایل/۳۶پیکربندی از وزیر/وزیرمتن/آراد/استعداد/یکان روی۱۲۵پیام مشکل‌دار. کاربر «یکان بوم» را کنار گذاشت؛ پیگیری نشود. منابع/اعداد در `review/font-sources-20261104.json` و `review/font-dimensions-20261104.json`.
- انتخاب: وزیرمتن **Medium500،۱۲px واقعی،gamma0.75**؛ TTFدست‌نخورده/OFL. کل۲۱۱۲پیام همین فونت را دارند؛۱۱pxfallbackوجود ندارد. اطلس۲۰۰سلول/۲۵۶۰۰B،۱۵۸۷۲Bکمتر ازalpha1؛اندازهROM به‌علت چیدمان ثابت مانده است.
- `font_profile_v5`/`glyph_raster_v5`: شکل‌دهی logicalHarfBuzz/FreeType به‌جای اعتماد به aliasخالی؛liga/rlig/calt/clig/kernخاموش،mark/mkmkفعال. نیازPython:extra fonts؛freetype-py2.5.1 وlibharfbuzzسیستم.
- `stream_v6`: فلش۱۲px برجوهرگزینه وسط‌چین عمودی شد و۱۳خطا رفع شد؛رزروآیکنcompact۱۲+۱سایه باguardX<=224. شش بازنویسی هم‌معنی در `translations/font-choice-20261104/`؛40B1فقطNEWLINEشماره۲ازنظرچیدمانsoftاست،خودکنترل/FISH_INFO/NAME/revealثابت‌اند. انتخاب وOCARINAازsoftreflowمنع‌اند. واژه‌نامه/لحن helperثابت؛humanapproved=0.
- fitپین‌شده: `private/font-choice-fit-20261104-c3/fit-report.json`،SHA2e3cf051e3486db0f4cf0a76ddf2d4b4ac4bf34225aec958f62885c6b350a1c7؛۲۱۱۲پیام/۳۴۱۴صفحه/۱۴۳انتخاب.0300/088BفقطBACKGROUNDبی‌متن‌اند؛086Fفقطفرمانساز.
- کارخانهٔ `native/oot_v9_font_choice/` برایROMموفق **فریز** است؛runtimeهمانv8a2بااصلاحآیکنA/Cپسازcachewipeونشانگرپایانزیربدنه است. نام‌های داخلیV6/V7/V8برایABIعمداًباقی‌اند.

## حدود آزمون و ادامه

۲۶آزمون مرتبط پیکسل/شکل‌دهی مستقل/کنترل/فلش/C99/ASan/pruning،۱۲۵سنجش ابعادی،بازخوانی همهٔپیام‌ها/جدول‌ها/UI/relocation وCRC،BPSroundtrip/ردورودی‌اشتباه/ZIPreadbackگذشتند. گزارش: `review/font-choice-build-20261104.json`.

طبق آخرین درخواست کاربر **هیچ شبیه‌ساز تازه یا آزمون کل بازی اجرا نشد**. قدم بعدی فقطبازخورد خواناییA02s/M64PlusFZ ومواردگزارش‌شده است. تصویر `review/font-choice-20261104-native2x.png` نمونهٔچیدمان است،نه اسکرین‌شات. چهرهٔزلدا/FZ،A-Decide/B-Cancel،پذیرش انسانی،Windows/Androidتازه وPALهنوزبازند؛حل‌شده ادعا نشوند.

برای صرفه‌جویی [TOKEN_EFFICIENCY_FA.md](TOKEN_EFFICIENCY_FA.md) را به‌کار ببرید؛کل بانک بازترجمه نشود. فقط درصورت نیاز به علت تاریخی/فرمان قدیمی، [تاریخچهٔ این مرحله](HANDOFF_FONT_CHOICE_HISTORY_20261104_FA.md) را بخوانید.

## ذخیره و بازیابی

`python3 scripts/resume.py --check` سپس taskE17؛پسازهرگام checkpoint.py،resume--check،commit/pushفقطHEAD:codex/ootfa-progress وremoteSHA/bundle/رسید. کد/پچ/راهنما رویGit؛ROM/انگلیسی استخراجی/دارایی‌ها/عکس/SRAM فقطprivate. پشتیبان خصوصی محلی است،Driveنیست. لینکGitHubخصوصی بدونورود404؛download_urlموقت است و توکنش درsourceذخیره نشود.

درخت موفق: `private/builds/oot-v6a2-cluster-v7-fontchoice-20261104-a2`؛prefixقدیمی برایguardفریزextrasلازم است. دادهٔفونت/fitپیشازساخت در `private/checkpoints/font-choice-20261104-prebuild/` پشتیبان دارد. شکستpathقبل ازbuildباdeltaتأییدشده در `private/checkpoints/font-choice-failed-generation-20261104/` محفوظ است؛receipt/manifest و os.readlinkخام برایsymlinkبه‌کاررود. ENOSPCcloneفقطکپی‌هایبایت‌یکسان بود؛receiptدر `private/font-choice-20261104/clone-enospc-a2.json`؛پسازآزادشدن واقعی۳٫۱GBساختa2موفق شد. درخطایفضا،بهdfقبل ازcloneاعتمادکنید و اصل/خروجی یکتا را بی‌پشتیبان پاک نکنید.

پشتیبان نهایی تأییدشده: `private/checkpoints/font-choice-v9-built-20261104/`؛archive178470988B/SHA449558b8ace26454ad3dd2724eed877772f86d39bf0a3bbdf257e5ce286d4105.۵۷۸۴فایلِتغییرکرده/خروجی و۵symlinkازarchiveبازخوانی شد؛۷۶۸۱۶فایلِیکسانباbaseدرmanifestهش دارند. درخت موفق حذف نشده است. `backup_build.py`،manifestوreceiptدرهمانپوشه‌اند؛bundle/رسیدpushنهاییهمهمان‌جاذخیرهشود. بازسازیفقطدرمقصدتازه وطبقmanifest،نه رویاصل محافظت‌شده.

اگر کاربر دوباره404دانلودگزارش کرد: `docs/DOWNLOAD_ALPHA2_FA.md`؛ZIPموجود/هش ثابت است. لینکrawموقت منقضی می‌شود؛صفحهٔثابتGitHubباورودحسابمجاز روشپایداراست. بررسی۱۹:۳۰UTCبدونتوکن/توکن‌نامعتبر404وتوکنتازهHTTP200باSHAمنطبق بود؛لینک تازهفقطهنگامتحویل بسازید و هیچتوکن درفایل ذخیره نکنید.

دریافتجدیدباخواستصریحکاربر «هرجوری»: بستهٔZIPفقطپچ/راهنمارویGofileآپلودشد: https://gofile.io/d/xTBD975Q ،نامZelda-FA-v08-alpha2-patch.zip. statusok/اندازه2232665وصفحهHTTP200تأییدشد؛SHAبازدانلودباینریدرGofileبررسی‌نشد(APIcontentsنیازبهحساب/Premiumدارد)؛ادعایبیشترنشود. فایل/پچاصلیبی‌تغییراست. receiptخصوصیexternal-delivery.json؛سرویس‌هایغیرفعال/نیازمنداحرازهویترا دوبارهامتحاننکنید.
