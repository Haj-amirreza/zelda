# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-11-01T06:36:32.009434+00:00`

تسک بعدی: **B11 — صفحه‌های چهارخطی**؛ وضعیت: `in_progress`

دستورکار: [03_LAYOUT_MEMORY_FA.md](03_LAYOUT_MEMORY_FA.md)

## آخرین جزئیات

adapterسورس و fit کامل انجام شد؛1862پیام/2958صفحه،543جدید/0حذف،252رد؛1319wire وatlasقبلی بایت‌یکسان.12تست nativev4 پاس شد؛ ROM تازه هنوز ساخته نشده است.

## اقدام بعدی

.venv/bin/python native/oot_v4/build.py --stage generate سپس --stage build؛ بعد readback/CRC/relocation و اجرای مقدمهٔ10صفحه‌ای و میدو رویRice4MB. نام فارسی/UIجدید هنوز انجام نشده‌اند.

## وضعیت متن

draft: 2114؛ completed: 0؛ missing: 0

## کنترل شروع

```bash
cd /workspace/zelda
python3 scripts/resume.py --check
python3 scripts/resume.py --task B11
```

## مراجع

- [دستور کلی](README_FA.md)
- [دفتر همهٔ تسک‌ها](tasks.json)
- [شرح پیشرفت](../PROGRESS_FA.md)
- [وضعیت پروژه](../../PROJECT_STATE.json)

وجود فایل خصوصی/گزارش قدیمی به‌معنی آزمون تازه نیست؛ مرحلهٔ L10 را دوباره اعمال نکنید.
