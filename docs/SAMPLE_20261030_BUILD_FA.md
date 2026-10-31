# ساخت نمونهٔ مستقل ۱۳۱۹پیام و ۳۴ منو

این مرحله از commit `2512376` و راهنمای `HANDOFF_MAIN_CHAT_2026-10-30_FA.md` ادامه یافت. L10 و بررسی helper تکرار نشدند. نمونه هنوز در مرحلهٔ پیش از build است؛ این سند با نتیجهٔ واقعی مراحل بعد تکمیل می‌شود.

## دروازهٔ آزمون موتور؛ انجام‌شده

- fixture C با `textBoxType`، `TEXTBOX_TYPE_NONE_NO_SHADOW` و `R_TEXT_DROP_SHADOW_OFFSET` تطبیق یافت.
- oracle مستقل از پیکسل‌های واقعی I4 فونت DMA21 آمریکا و فونت وزیرمتن ساخته می‌شود؛ دادهٔ بازی فقط در `private/` است.
- ده نام الزامی، هر۶۵ نویسهٔ نام، `j` دو سوی نام، چند نام، فاصله، همهٔ۱۲ آیکون واقعی، لبه‌ها، سایه و دادهٔ خراب بررسی شدند. strict C99 و ASan/UBSan گذشتند؛ دو آزمون پیکسلی بدون skip.
- کد `0xAB` خارج از فونت۱۳۹سلولی و در تمام corpus بدون کاربرد است؛ compiler/runtime پیش از DMA آن را رد می‌کنند. `0x9F..0xAA` حفظ شدند.
- ۱۲۸ تست اصلی، ۷ تست pipeline، ۳ تست سنجهٔ NAME، ۶ تست prepare و ۸ تست adapter RAQM گذشتند. آزمون۱۳تایی RAQM جزو مجموعهٔ اصلی است؛ شمارها با هم جمع مضاعف نشوند.

شواهد: `private/reviews/sample-host-validation-20261030.json`، `private/reviews/v3-runtime-pixels-c5bbd_pv/validation-summary.json` و `private/reviews/sample-pipeline-review-dk0q4tma/review.json`.

## ورودی و حفاظت ساخت

در snapshot این محیط، درخت R02 و خروجی RAQM چت دیگر غایب بودند. درخت از همان آرشیو دارای هش، بدون بازنویسی مقصد موجود، بازیابی شد. revision، source، Makefile، ROM فشرده/بازشده و پنج symlink با تحویل برابرند؛ بازسازی pristine تکرار نشد. شواهد: `private/reviews/main-chat-preflight-u7lp516h/preflight.json`.

۳۴ بافت در `private/ui-font/sample-20261030-raqm` تازه تولید و همهٔ PNG/IAها با مرجع محفوظ برابر شدند. این کار بازسازی ورودی محیط است؛ نصب ROM تازه را ثابت نمی‌کند.

fit تازه: ۱۳۱۹ پیام/۱۷۰۶ صفحه، با همان انتخاب پین‌شدهٔ `53a6d0566d1375c1afd02118ddc36325c876e7b4b3faf65f4946273274c5e91b`. حداکثر raw با padding برابر۱۲۷۳، decoded برابر۱۰۹ و cache برابر۱۶ است. ۵۷۱ layout، ۱۹۵ unsupported و ۲۹ raw-limit بیرون این نمونه‌اند. حالت wrap با۱۳۲۰پیام وارد نمونه نمی‌شود. گزارش: `private/reviews/sample-corpus-fit-pzzztqm4/corpus-fit/summary.json`.

ابزار ساخت اکنون snapshot واقعی فایل‌های تولیدشده و نصب‌شده، برابری نصب با خروجی، پاکی سورس/Makefile، ترتیب مراحل، بازتولید stock PNG و تطبیق IA را بررسی می‌کند. ROM فقط پس از موفقیت هر دو readback پیام و UI به مقصد نهایی منتشر می‌شود. خروجی‌های قدیمی محفوظ‌اند.

## فرمان بعدی دقیق

از `/workspace/zelda`، پس از checkpoint و حفظ سورس:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python native/oot_v3/build.py --stage generate
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python native/oot_v3/build.py --stage build
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python native/oot_v3/build.py --stage verify
```

درخت: `private/builds/oot-v3-sample-20261030`؛ خروجی: `private/ootfa-v3-sample-20261030.z64`؛ گزارش: `private/ootfa-v3-sample-20261030-build.json`. مراحل با snapshot ثابت ادامه می‌یابند؛ فایل ورودی پس از generate تغییر نکند. این فرمان‌ها تا وجود گزارش واقعی، نتیجهٔ موفق محسوب نمی‌شوند.

بعد: CRC6105، تطبیق stream همهٔ IDها و۳۴IA، roundtrip مستقل BPS، مشاهدهٔ Linux/Rice/۴MB، سپس تکمیل کارت `USER_TEST_SAMPLE_FA.md` و بستهٔ تست. اجرای Android/Windows و پذیرش کامل E09/تمام بازی هنوز انجام نشده‌اند.

## نتیجهٔ generate؛ انجام‌شده

مرحلهٔ generate با exit0 تمام شد؛1319stream/1706صفحه و34PNG در درخت مستقل نصب شدند. اطلس همین زیرمجموعه248glyph/31744بایت است؛ فونت249تایی گزارش کل corpus با فونت زیرمجموعه اشتباه نشود. raw حداکثر1273، decoded109 و cache16 است؛ skeleton همهٔ کنترل‌های منبع تطبیق یافت. گزارش `private/ootfa-v3-sample-20261030-build.json` با status=`generated-not-built` ذخیره شد. این مرحله هنوز ROM قابل‌بازی نمی‌سازد. فرمان بعدی `--stage build` با همان ورودی ثابت است.

## نخستین ساخت و اصلاح بررسی relocation

IDO و فشرده‌سازی موفق بود.1319پیام و34IA تطبیق یافتند؛ مقایسهٔ خام همهٔ DMAها، تغییر آدرس‌های عادی ناشی از linker را رد کرد. verifier تازه همسانی linker script، partiallink و589object ورودی را کنترل و97914relocation در430segment را با حساب دقیق HI16/LO16/32/26 اثبات کرد؛7تست و crosscheck مستقل GNUobjdump گذشت.1076DMA دیگر برابرند. گزارش `private/reviews/sample-ui-linked-audit-20261031.json` این مسیر یکپارچه را هم تأیید کرد.

attemptاول، generated، درخت کامل، record و لاگ‌ها در `private/checkpoints/sample-attempt1-20261031/` حفظ شدند. snapshot قدیمی دور زده نشد؛ با recipeاصلاح‌شده از مقصد تازه generate/build/verify انجام می‌شود. مشاهدهٔ محدود K/ناوی/رنگ/منو/حرکت درLinux/Rice/4MB برای SHA=`26090e79e419e5782604755fe652abc09895b35f5a3b2f922e3a2a2d0a6787f6` ثبت شده؛ frame11000 پیام انگلیسی0x109A خارج از نمونه است. این مشاهده پذیرش کل E09 یا دستگاه واقعی نیست.
