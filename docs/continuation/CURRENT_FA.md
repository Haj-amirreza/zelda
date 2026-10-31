# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-10-31T17:30:16.438439+00:00`

تسک بعدی: **E09 — حریم واقعی جوهر**؛ وضعیت: `in_progress`

دستورکار: [02_ENGINE_FA.md](02_ENGINE_FA.md)

## آخرین جزئیات

generate نمونهٔ مستقل موفق شد:1319پیام/1706صفحه،248glyph و31744بایت atlas؛ کنترل‌های تمام پیام‌های منتخب حفظ شدند و34بافت نصب شد. ROM هنوز build نشده است.

## اقدام بعدی

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python native/oot_v3/build.py --stage build را اجرا کن؛ snapshot تولید/نصب ثابت بماند. سپس --stage verify، CRC/BPS و مشاهدهٔ Linux/Rice/4MB و تکمیل کارت تست.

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
