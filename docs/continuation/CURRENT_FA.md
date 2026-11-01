# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-11-01T17:41:22.155958+00:00`

تسک بعدی: **E14 — نام و عدد/زمان پویا**؛ وضعیت: `in_progress`

دستورکار: [02_ENGINE_FA.md](02_ENGINE_FA.md)

## آخرین جزئیات

v0.7 بسته‌بندی شد. ممیزی TOKENS در DYNAMIC_TOKENS_AUDIT_V08: handler واقعی، نوع s16، رفتار 1..3 رقم، خطر زیر0/بیش999، سه ID نخست و تفکیک57مانع ثبت شد. قرارداد/سنجه و runtime خانوادهٔ عدد هنوز پیاده نشده است.

## اقدام بعدی

HANDOFF_V07 و ممیزی DYNAMIC_TOKENS_AUDIT_V08 را بخوان؛ نخست reserve رقم را با پیکسل stock/advance/scale/shadow و قرارداد anchor نسخه‌دار/حد decoded/cache تثبیت کن. سپس runtime/adapter مستقل نسخهٔ تازه برای TOKENS0024/0028/0029 و تست‌های مرزی Python/C؛ v0.7 و اصلاح44draft دوباره ساخته/اعمال نشوند.

## وضعیت متن

draft: 2114؛ completed: 0؛ missing: 0

## کنترل شروع

```bash
cd /workspace/zelda
python3 scripts/resume.py --check
python3 scripts/resume.py --task E14
```

## مراجع

- [دستور کلی](README_FA.md)
- [دفتر همهٔ تسک‌ها](tasks.json)
- [شرح پیشرفت](../PROGRESS_FA.md)
- [وضعیت پروژه](../../PROJECT_STATE.json)

وجود فایل خصوصی/گزارش قدیمی به‌معنی آزمون تازه نیست؛ مرحلهٔ L10 را دوباره اعمال نکنید.
