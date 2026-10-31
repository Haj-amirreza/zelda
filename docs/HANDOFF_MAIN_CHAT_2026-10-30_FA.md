> این تحویل تاریخی ادامه یافته است؛ برای وضعیت زنده، `docs/continuation/CURRENT_FA.md` و `docs/SAMPLE_20261030_BUILD_FA.md` را بخوانید. fixture و hostgate رفع شده‌اند؛ دستور قدیمی توقف یا جست‌وجوی سورس تکرار نشود.

# تحویل به چت اصلی — توقف ۳۰ اکتبر ۲۰۲۶

**کاربر خواست همهٔ کارها متوقف، روی ریپو ذخیره و با توضیح به چت اصلی منتقل شوند.** همهٔ عامل‌ها و فرایندهای کاری متوقف شده‌اند. این تغییرها عمداً WIP هستند؛ نمونهٔ جدید آمادهٔ تست ساخته نشده است.

## وضعیت ریپوها

- پیش از این زیرمرحله، شاخهٔ اصلی پروژه `codex/ootfa-progress` و remote روی `ce2b863cab25b242b2ad4b23f6191b01bbe5627c` بودند؛ commit تازهٔ دیگری نبود. main دست‌نخورده است.
- helper بعد از fetch و تأیید `ls-remote` همچنان `d03f657a524edcfa711e114a829c90aa1c49872a` است؛ checkout پاک و تغییر تازه ندارد. L10 تکرار نشود.
- helper: ۱۶ تست Python و ۸ تست Node/BPS این جلسه passed؛ مانع EPERM قبلی رفع شده. این‌ها آزمون واقعی مرورگر گوشی نیستند.

## کارهای ذخیره‌شده

1. `native/oot_v3/build.py`: helper تازهٔ مرحله‌ای generate/build/verify برای نمونهٔ **۱۳۱۹ پیام + ۳۴ منوی RAQM**، با مقصد جدا `private/builds/oot-v3-sample-20261030` و خروجی `private/ootfa-v3-sample-20261030.z64`. از منطق نسخهٔ دوم بازسازی شده؛ source controls، cache و ROM readback و نصب IA را بررسی می‌کند. فقط `--help` و parsing آن اجرا شده؛ **generate/build/verify اجرا نشده و کل pipeline پذیرفته نیست**.
2. `native/oot_v3/supported-ids.json`: انتخاب ۱۳۱۹ ID از گزارش fit محفوظ؛ هش مرتب با newline برابر `53a6d0566d1375c1afd02118ddc36325c876e7b4b3faf65f4946273274c5e91b`. این شمار، پیام نصب‌شدهٔ ROM تازه نیست.
3. WIP در `ootfa_v3_runtime.inc`، `name_metrics.py` و `prepare.py`: guardهای raw/cache/descriptor/metadata، pin سورس NAME، بررسی زودهنگام مقصد نصب و سیاست سایهٔ اصلی با حاشیهٔ یک‌پیکسلی. **پس از این ویرایش‌ها هیچ تستی اجرا نشده است.**
4. `docs/USER_TEST_SAMPLE_FA.md`: راهنمای FZ روی Phone3a/A02s و Windows، پچ USA1.0، SRAM و گزارش اشکال. کارت build/هش/دامنه عمداً خالی است؛ فقط پس از ساخت واقعی پر شود. بستهٔ `private/user-test-packets/<BUILD_ID>/` هنوز ساخته نشده.
5. R02: پایه/v1 از آرشیو معتبر به مقصد ماندگار تازه بازگردانی شدند؛ اصل‌ها و ساخت‌های قبلی محفوظ‌اند. فایل verification مستقل پیش از توقف نوشته نشد؛ نتیجهٔ کامل زیر در state و پشتیبان این توقف ثبت شده است.

## نخستین مانع در ادامه؛ قبل از هر generate/build

fixture کنونی `native/oot_v3/test_runtime.c` هنوز فیلد `textBoxType` و ثابت/ماکروهای `TEXTBOX_TYPE_NONE_NO_SHADOW` و `R_TEXT_DROP_SHADOW_OFFSET` جدید را ندارد؛ **تست C فعلاً آمادهٔ کامپایل نیست**. اول fixture را با ABI حداقلی صحیح تطبیق بده و ماتریس مستقل f/T، دو سوی NAME، چند NAME، آیکون، bounds و سایه را کامل کن. تست‌های قدیمی ۲۸ اکتبر را نتیجهٔ این WIP حساب نکن.

پس از review و passing آزمون مرتبط، در مقصد تازه generate کن. generator هنوز READY نگرفته بود. source v2 و ROMهای قدیمی دست‌نخورده‌اند. اصل هدف یک ROM واقعی N64 روی FZ/Windows است؛ پورت جایگزین نشود.

## R02 و مسیر دقیق ساخت

```text
pristine source: /workspace/zelda/private/builds/restored-20261030/zelda-oot-reference
restored v1: /workspace/zelda/private/builds/restored-20261030/zelda-oot-persian
Git HEAD: 14759abf9abb4295de142cdc1452998630ea70fb
z_message.c SHA256: 3fa1499928a708a90981aeeffc923eaf339bb36fd022ebb4e5ea8a286fecc161
English macro SHA256: bb5a6b6beb471669a55e59306c698daf6780f073a5a402f16af5109b468f95ed
Makefile SHA256: 41497f8d5c3c0b11d944582e4f3e3fc7e7cd11988b28b788aeeafddfa9f21b6f
compressed/base SHA256: c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506
decompressed SHA256: 287fa2b8641725679229decef7f7b61459e795ad3c15ab0f69e0b818fc0ec762
```

source pristine پاک، ۲۶۸۱ object و پنج symlink سالم دارد. activation محلی ld/objcopy2.44 را اجرا کرد؛ IDO7.1/5.3 موجودند. هیچ make یا emulator این جلسه اجرا نشد. هنگام build هر دو `VERSION=ntsc-1.0 REGION=US` و برای تغییر عمدی `COMPARE=0` لازم‌اند؛ flags اصلی تغییر نکنند.

پس از رفع مانع و review helper جدید، فرمان موجود برای مرحلهٔ تولید:

```bash
cd /workspace/zelda
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python native/oot_v3/build.py --stage generate
```

این فرمان فعلاً **دستور ادامهٔ پس از آزمون** است، نه کاری که انجام شده باشد. UI از `private/reviews/R01-raqm-nszzxnec/generated` گرفته می‌شود. سپس `--stage build` و `--stage verify` فقط با snapshot همان ورودی‌ها؛ خروجی‌های قبلی بازنویسی نشوند. بعد CRC/BPS/readback و تصویر واقعی Linux/Rice/۴MB؛ تازه پس از آن کارت تست کاربر را تکمیل کن. کل ۱۳۱۹ پیام هنوز آزمون درون‌بازی ندارند.

## شروع مستقل در چت اصلی

```bash
cd /workspace/zelda
python3 scripts/resume.py --check
python3 scripts/resume.py --task R01
```

متن آماده: «پروژهٔ زلدای فارسی را از docs/HANDOFF_MAIN_CHAT_2026-10-30_FA.md و AGENTS/PROGRESS/PROJECT_STATE ادامه بده. هر دو ریپو بررسی شده‌اند؛ L10 را تکرار نکن. WIP موتور هنوز آزمون نشده و fixture C نیاز به تطبیق سایه دارد. نخست این مانع را رفع و آزمون کن، سپس helper build تازه را بررسی و نمونهٔ۱۳۱۹+۳۴ بساز؛ شواهد، پچ و راهنمای تست گوشی/ویندوز آماده کن. هر زیرمرحله را با checkpoint و push تأییدشده حفظ کن.»

پشتیبان این توقف: `private/checkpoints/handoff-20261030/`؛ bundle کد و رسید SHA راه دور. داده‌های private قبلی و ROMها در پشتیبان‌های پیشین‌اند؛ درخت‌های R02 دوباره از همان آرشیو معتبر قابل‌بازیابی‌اند و به `/tmp` وابسته نیستند.
