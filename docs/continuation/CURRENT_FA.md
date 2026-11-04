# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-11-04T11:19:22.078871+00:00`

تسک بعدی: **E17 — فونت خواناتر و رفع آیکن‌های ساز در اجرای واقعی**؛ وضعیت: `in_progress`

دستورکار: [HANDOFF_FONT_QUALITY_20261104_FA.md](HANDOFF_FONT_QUALITY_20261104_FA.md)

## آخرین جزئیات

اولینROMفونت12SBساخته/246تستpassed/A-Cواقعاًدرستشد؛ولیmarkerstockروی3پیکسلخانداندرdense5067افتاد. نسخهٔجداnative/oot_v8_font_a2باhelperY+66ودوendcallاصلاح،2تستC99/ASanگذشت. fitb2ثابت؛buildنهاییلازم.

## اقدام بعدی

HANDOFF_FONT_QUALITY_20261104_FAبخشa2:save سپسnative/oot_v8_font_a2/build.py generate/build. readback/CRC؛همان5067نشانگربدونهم‌پوشانی،086Dآیکن،boot/آغاز4MBبامپجدید؛سپسalpha2جدابساز.

## وضعیت متن

draft: 2114؛ completed: 0؛ missing: 0

## کنترل شروع

```bash
cd /workspace/zelda
python3 scripts/resume.py --check
python3 scripts/resume.py --task E17
```

## مراجع

- [دستور کلی](README_FA.md)
- [دفتر همهٔ تسک‌ها](tasks.json)
- [شرح پیشرفت](../PROGRESS_FA.md)
- [وضعیت پروژه](../../PROJECT_STATE.json)

وجود فایل خصوصی/گزارش قدیمی به‌معنی آزمون تازه نیست؛ مرحلهٔ L10 را دوباره اعمال نکنید.
