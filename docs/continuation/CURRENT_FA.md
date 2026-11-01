# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-11-01T22:07:59.020017+00:00`

تسک بعدی: **U13 — نام فارسی و SRAM**؛ وضعیت: `in_progress`

دستورکار: [04_UI_NAME_FA.md](04_UI_NAME_FA.md)

## آخرین جزئیات

codec هشت‌بایتی و کیبورد/preview/file-select با NAME markerF0، legacy حفظ‌شده و تست C/Python/IDO ذخیره شدند. اتصال دو decoder/draw گفت‌وگو در حال پیاده‌سازی است؛ آزمون واقعی ذخیره/بارگذاری انجام نشده.

## اقدام بعدی

UPGRADE_V08 را بخوان؛ message.inc/message_adapter.py عامل نام را دریافت و پس از runtimev6 به source انتخابی و اصلی انگلیسی/ژاپنی متصل کن. taggedNAME پیش از Font_LoadChar باید bypass شود؛ stockcache صفر، decoded حداکثر8، sidecar و bbox/scale صریح. سپس host/ASan و build مستقل با UI/title/فونت/عدد و readback؛ ROMv0.7 دوباره ساخته نشود.

## وضعیت متن

draft: 2114؛ completed: 0؛ missing: 0

## کنترل شروع

```bash
cd /workspace/zelda
python3 scripts/resume.py --check
python3 scripts/resume.py --task U13
```

## مراجع

- [دستور کلی](README_FA.md)
- [دفتر همهٔ تسک‌ها](tasks.json)
- [شرح پیشرفت](../PROGRESS_FA.md)
- [وضعیت پروژه](../../PROJECT_STATE.json)

وجود فایل خصوصی/گزارش قدیمی به‌معنی آزمون تازه نیست؛ مرحلهٔ L10 را دوباره اعمال نکنید.
