# مبنای مستقل PAL1.1 / 50Hz

کاربر حفظ نسخهٔ منطقه‌ای واقعی را انتخاب کرده است: PAL اروپایی باید50Hz و دارای
قالب/رفتار منطقه‌ای خودش بماند؛ تبدیل ورودی PAL به نسخهٔ آمریکا هدف این مرحله نیست.
این مرحله فقط ساخت pristine است و هنوز هیچ port فارسی برایPAL ساخته نمی‌شود.

ورودی خصوصی `private/base-pal-11.z64`، اندازه33,554,432بایت، هدر `NZLP` و revision1،
SHA256=`74f9266fd7fa23cc700b5b46a21fbe99cdc6ea10438bc4b48eeb625763b8611c` و
MD5=`d714580dd74c2c033f5e1b6dc0aeac77` است؛ با checksum اصلی compressed PAL1.1 برابر است.
منبع پین‌شده zeldaret/oot روی `14759abf9abb4295de142cdc1452998630ea70fb` است.

در Makefile اصلی، تنظیم درست `VERSION=pal-1.1 REGION=EU`، platform=N64، revision1
و compiler=IDO است؛ `COMPARE=1` و `NON_MATCHING=0` حفظ می‌شوند. در config این نسخه،
DMA table از `0x7950` و text_lang=PAL است؛ آدرس‌ها/جدول‌های سه زبان باUS یکی نیستند.
راستی‌آزمایی این مبنا جایگزین بررسی جداگانهٔ50Hz/زمان‌بندی/متن/ذخیره در port آینده نیست.

helper اصلی و دستورهای واقعی در [native/pal_baseline_v1](../native/pal_baseline_v1/README.md)
ذخیره شده‌اند. مقصد تازه:
`private/builds/oot-pal11-reference-20261102`؛ clone محلی با `--no-hardlinks` ساخته می‌شود.
هیچ ROM دانلود نمی‌شود. چهار آرشیو compiler موجود با signature اصلی کنترل و کپی
می‌شوند؛ فقط virtualenv آماده با symlink بازاستفاده می‌شود. recipe ارتقای pip/venv
اجرا نمی‌شود و نوشتن bytecode غیرفعال است. تمام ابزارها/استخراج/آبجکت‌ها در مقصد تازه‌اند.

همهٔ فرمان‌های build/extract/compress حداکثر `-j2`/`N_THREADS=2` دارند. source/ROMهای
اصل و درخت‌های US تغییر نمی‌کنند. record و log خصوصی در
`private/reviews/pal11-baseline-20261102/` وضعیت واقعی هر فرمان را نگه می‌دارند.

## نتیجهٔ ساخت pristine؛ ۳ نوامبر ۲۰۲۶

clone مستقل، کنترل ورودی/compiler archiveها، setup/استخراج، ساخت و compression
همگی گذشتند. `COMPARE=1`، هر دو checksum اصلی را تأیید کرد؛ helper هم **تمام بایت‌های**
خروجی compressed را با ورودی اصلی مقایسه کرد و برابر یافت.

| خروجی خصوصی | اندازه | MD5 | SHA256 |
| --- | --- | --- | --- |
| `build/pal-1.1/oot-pal-1.1.z64` |55,398,400بایت|`fee6fe6e4cc6228aae02e15c40168aa1`|`6cc934d81f9d3b2860c36478a6709edc7bb11a065bc7e07f4047f1ec3084d10b`|
| `build/pal-1.1/oot-pal-1.1-compressed.z64` |33,554,432بایت|`d714580dd74c2c033f5e1b6dc0aeac77`|`74f9266fd7fa23cc700b5b46a21fbe99cdc6ea10438bc4b48eeb625763b8611c`|

مسیرها نسبت به checkout مستقل‌اند. CRC خروجی compressed=`B2055FBD / 0BAB4E0C` و
خروجی uncompressed=`DC55D061 / 3DAE7468` است. هدر/رفتار منطقه‌ای و کد PAL اصلی با
ساخت بیت‌به‌بیت حفظ شده‌اند؛ آزمون اجرایی PAL روی گوشی/ویندوز در این مرحله انجام نشد.

فرمان نهایی انجام‌شده، و قابل تکرار بدون بازسازی:

```bash
.venv/bin/python native/pal_baseline_v1/build.py --stage verify
```

record نهایی `private/reviews/pal11-baseline-20261102/record.json` با SHA256 برابر
`44ea21ba109a4fc08ce54f4dbcd798096a3937c09789f0cbeeca5766d903ad46` است. وضعیت آن
`pristine-pal11-matched-no-persian-port` است. همهٔ ورودی‌های محافظت‌شده، از جمله ROMهای
اصل PAL/US و source و خروجی pristine US، بعد از مراحل دوباره با هش کنترل شدند.
درخت pristine اصلی و checkout مستقل هیچ تغییر tracked ندارند.

وابستگی‌ها و هش config/checksum/Makefile در `preflight.json` خصوصی ذخیره‌اند؛ نمونه:
crunch64=0.6.2، ipl3checksum=1.3.1، PyYAML=6.0.3 و pyelftools=0.30. این موفقیت
**فقط مبنای pristine PAL1.1** است؛ فارسی‌سازی، adapter منطقه‌ای، layout/نام/SRAM و
اعتبارسنجی runtime50Hz هنوز پیاده/اجرا نشده‌اند. نسخه‌های US موجود تغییر نکردند.
