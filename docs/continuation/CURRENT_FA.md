# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-10-30T21:13:10.103786+00:00`

تسک بعدی: **E09 — حریم واقعی جوهر**؛ وضعیت: `in_progress`

دستورکار: [02_ENGINE_FA.md](02_ENGINE_FA.md)

## آخرین جزئیات

دروازهٔ میزبان گذشت: oracle واقعی I4 فونت USA/وزیرمتن، 10نام و65نویسه، j دو طرف، چند NAME،12آیکون، سایه/داده خراب با strict C99 و ASan/UBSan. آیکون خارج از فونت AB که در corpus نیست رد شد. پذیرش درون‌بازی هنوز باز است.

## اقدام بعدی

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python native/oot_v3/build.py --stage generate را در مقصد تازه اجرا کن؛ سپس --stage build و --stage verify با snapshot ثابت؛ CRC/readback/BPS و مشاهدهٔ Linux/Rice/4MB و کارت USER_TEST_SAMPLE_FA را تکمیل کن.

## وضعیت متن

draft: 2114؛ completed: 0؛ missing: 0

## کنترل شروع

```bash
cd /workspace/zelda
python3 scripts/resume.py --check
python3 scripts/resume.py --task E09
```

## مراجع

- [دستور کلی](README_FA.md)
- [دفتر همهٔ تسک‌ها](tasks.json)
- [شرح پیشرفت](../PROGRESS_FA.md)
- [وضعیت پروژه](../../PROJECT_STATE.json)

وجود فایل خصوصی/گزارش قدیمی به‌معنی آزمون تازه نیست؛ مرحلهٔ L10 را دوباره اعمال نکنید.
