# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-11-02T20:43:18.977363+00:00`

تسک بعدی: **U13 — نام فارسی و SRAM**؛ وضعیت: `in_progress`

دستورکار: [04_UI_NAME_FA.md](04_UI_NAME_FA.md)

## آخرین جزئیات

codec/کیبورد/preview و هر دوNAMEdecoder/draw یکپارچه و host/IDO/ASan آزموده شدند.197main/26v6/6name/9title passed؛ fit2112/3414 بدونحذف، فقط2BACKGROUND بدونمتن اصلی‌اند. هنوزROM جدید/آزمون SRAM واقعی نداریم.

## اقدام بعدی

source یکپارچهٔ nativev6 را checkpoint/commit کن؛ سپس build.py --stage generate با مقصد جدید20261102، build و verify مستقل را انجام بده. تمام extras286/عنوان/نام،streamها وnative tables و بقیهٔDMA/relocation بازخوانی شوند؛ بعد title/کیبوردعلی/NAME/ذخیره/کپی/reload/وقت زنده/ساز در4MB مشاهده شوند. باگ صورت جدا A/B و profile بررسی شود؛ اختیاری‌هایthird-party بدون تأیید کاربر ادغام نشوند.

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
