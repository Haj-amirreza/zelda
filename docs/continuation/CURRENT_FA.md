# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-11-01T06:30:45.937805+00:00`

تسک بعدی: **B11 — صفحه‌های چهارخطی**؛ وضعیت: `in_progress`

دستورکار: [03_LAYOUT_MEMORY_FA.md](03_LAYOUT_MEMORY_FA.md)

## آخرین جزئیات

5تست profile و32تست stream پاس شد؛ nativev4 مستقل8KiB و سبکفشرده نوشته شد. C99/ASan/UBSan و2تست پیکسل واقعی گذشتند. adapterسورس/ساختROM هنوز غایب است؛ نتیجهٔ میزبان است.

## اقدام بعدی

native/oot_v4/README.md و NEXT_PATCH_V06_FA را بخوان؛ prepare.py نسخه‌پین‌شده برای selector/DMA/rawmacro بساز، دوatlas و metadatacompact را تولید و sourcehookها را آزمون کن. بعد fit کامل و build مستقل؛ فعلاً پچ جدید آماده نیست.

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
