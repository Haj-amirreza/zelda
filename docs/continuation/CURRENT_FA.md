# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-11-03T02:46:02.093644+00:00`

تسک بعدی: **Q10 — رگرسیون Linux با ۴MB**؛ وضعیت: `in_progress`

دستورکار: [05_VALIDATION_FA.md](05_VALIDATION_FA.md)

## آخرین جزئیات

ساخت و بازخوانی bf425 موفق، اما Epona برای47limb به564بایت نیاز داشت و به‌علت heap صفر، Graph fault کرد. کاهش واقعی arena برابر37888بایت است؛ v0.7 هنوز29040بایت آزاد داشت. v6a2/namev2 با DMA اطلس از ROM و cache موجود در حال تکمیل است.

## اقدام بعدی

خروجی‌های namev2/extras/PAL را بخوان و a2را با cache1..8 و فونت اصلی17792+اطلس24064 ادغام/آزمون کن. source را ذخیره، سپس a2در درخت تازه ساخته/بازخوانی و بوت/heap4MB/نام/ذخیره/ساعت/ساز مشاهده شود. bf425 منتشر نشود. USA60/PAL50 ساخت جدا دارند.

## وضعیت متن

draft: 2114؛ completed: 0؛ missing: 0

## کنترل شروع

```bash
cd /workspace/zelda
python3 scripts/resume.py --check
python3 scripts/resume.py --task Q10
```

## مراجع

- [دستور کلی](README_FA.md)
- [دفتر همهٔ تسک‌ها](tasks.json)
- [شرح پیشرفت](../PROGRESS_FA.md)
- [وضعیت پروژه](../../PROJECT_STATE.json)

وجود فایل خصوصی/گزارش قدیمی به‌معنی آزمون تازه نیست؛ مرحلهٔ L10 را دوباره اعمال نکنید.
