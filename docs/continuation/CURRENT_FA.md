# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-10-27T20:24:35.733216+00:00`

تسک بعدی: **R01 — بازیابی منبع نیمه‌تمام**؛ وضعیت: `ready`

دستورکار: [00_RECOVERY_FA.md](00_RECOVERY_FA.md)

## آخرین جزئیات

sourceهای stream_v3 و ui_font_raqm و adapterها/تست‌های متناظر غایب‌اند؛ گزارش ۱۳۱۹پیامی، candidate با ۳۴ برچسب RAQM و cacheها محفوظ‌اند. L10 انجام شده و دوباره اعمال نمی‌شود.

## اقدام بعدی

از /workspace/zelda، دستورهای R01 در docs/continuation/00_RECOVERY_FA.md را اجرا و تاریخچه/ref/آرشیوهای موجود را فقط برای یافتن source جست‌وجو کنید؛ یافته‌ها را با هش manifest تطبیق دهید. اگر source دقیق موجود نبود، تصمیم و قرارداد بازسازی تازه از v2 را ثبت کنید؛ پیش از build بعدی E09 الزامی است. L11/L12 مستقل ادامه می‌یابند.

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
