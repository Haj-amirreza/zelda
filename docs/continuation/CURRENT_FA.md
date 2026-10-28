# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-10-28T00:57:13.407696+00:00`

تسک بعدی: **R01 — بازیابی منبع نیمه‌تمام**؛ وضعیت: `in_progress`

دستورکار: [00_RECOVERY_FA.md](00_RECOVERY_FA.md)

## آخرین جزئیات

جست‌وجوی source تاریخی تمام شد؛ RAQM و compiler/native v3 با منشأ بازسازی تازه و تست‌های sourceدار محفوظ‌اند. ۳۴ بافت برابر مرجع و fit۱۳۱۹/۱۷۰۶ است؛ یکپارچه‌سازی native و helper batch build باقی است. کاربر درخواست توقف و ذخیره داد.

## اقدام بعدی

از docs/PAUSE_2026-10-28_FA.md ادامه بده: کد و شواهد R01 را بازبینی و native/oot_v3/prepare.py را از source فعلی در مقصد تازه generate کن؛ خروجی قبلی پیش از آخرین guardهاست. سپس R01/R02 و ماتریس کامل E09 را ادامه بده؛ ROM تازه هنوز ساخته نشده است. ZIP عربی محفوظ و فقط فهرست شده؛ پیش از پژوهش تکراری با پچ قبلی مقایسه شود.

## وضعیت متن

draft: 2114؛ completed: 0؛ missing: 0

## کنترل شروع

```bash
cd /workspace/zelda
python3 scripts/resume.py --check
python3 scripts/resume.py --task R01
```

## مراجع

- [دستور کلی](README_FA.md)
- [دفتر همهٔ تسک‌ها](tasks.json)
- [شرح پیشرفت](../PROGRESS_FA.md)
- [وضعیت پروژه](../../PROJECT_STATE.json)

وجود فایل خصوصی/گزارش قدیمی به‌معنی آزمون تازه نیست؛ مرحلهٔ L10 را دوباره اعمال نکنید.
