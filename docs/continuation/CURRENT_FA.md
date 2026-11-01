# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-11-01T12:08:18.071512+00:00`

تسک بعدی: **E13 — انتخاب دو و سه گزینه**؛ وضعیت: `in_progress`

دستورکار: [02_ENGINE_FA.md](02_ENGINE_FA.md)

## آخرین جزئیات

nativev5/compile16تست و163main پاس؛ fitنهایی2057پیام/3319صفحه،138choice،195افزوده/0حذف،57خاص‌باقی.44draft+یکblanknewlineپین‌شده اصلاحشد؛ ROMجدیدهنوزنیست.

## اقدام بعدی

.venv/bin/python native/oot_v5/build.py --stage generate سپس --stage build؛ readbacknativechoices/atlas/bank،trimو4MB،branchهای1035/1038/1016/006B و004C/00A4/0338 را باfixtureخصوصی/ورودیواقعی ببین. v06دوبارهساخته نشود.

## وضعیت متن

draft: 2114؛ completed: 0؛ missing: 0

## کنترل شروع

```bash
cd /workspace/zelda
python3 scripts/resume.py --check
python3 scripts/resume.py --task E13
```

## مراجع

- [دستور کلی](README_FA.md)
- [دفتر همهٔ تسک‌ها](tasks.json)
- [شرح پیشرفت](../PROGRESS_FA.md)
- [وضعیت پروژه](../../PROJECT_STATE.json)

وجود فایل خصوصی/گزارش قدیمی به‌معنی آزمون تازه نیست؛ مرحلهٔ L10 را دوباره اعمال نکنید.
