# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-10-30T20:38:21.361812+00:00`

تسک بعدی: **R01 — بازیابی منبع نیمه‌تمام**؛ وضعیت: `in_progress`

دستورکار: [00_RECOVERY_FA.md](00_RECOVERY_FA.md)

## آخرین جزئیات

توقف صریح کاربر برای انتقال به چت اصلی. helper build۱۳۱۹+۳۴ و ID list ذخیره‌اند؛ R02 آماده است. WIP guard/سایه پس از ویرایش آزمون نشده و fixture C برای فیلد/ماکروهای تازه آماده نیست؛ هیچ نمونهٔ جدید ساخته نشده.

## اقدام بعدی

اول docs/HANDOFF_MAIN_CHAT_2026-10-30_FA.md را بخوان؛ fixture test_runtime.c را برای textBoxType و TEXTBOX_TYPE_NONE_NO_SHADOW و R_TEXT_DROP_SHADOW_OFFSET تطبیق بده و ماتریس مستقل E09 را اجرا کن. سپس helper تازه native/oot_v3/build.py را review و فقط بعد از passing، در مقصد جدا generate/build/verify کن؛ راهنمای USER_TEST_SAMPLE_FA هنوز کارت build خالی دارد.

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
