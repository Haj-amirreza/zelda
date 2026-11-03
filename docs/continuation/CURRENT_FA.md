# نقطهٔ ادامهٔ خودکار

این فایل توسط scripts/checkpoint.py تولید می‌شود؛ دستی ویرایش نشود.

زمان checkpoint: `2026-11-03T08:16:17.400247+00:00`

تسک بعدی: **L13 — بازترجمه و بازبینی کامل طبق مرجع helper**؛ وضعیت: `in_progress`

دستورکار: [01_TRANSLATION_FA.md](01_TRANSLATION_FA.md)

## آخرین جزئیات

به درخواست تازهٔ کاربر بازترجمه ازمنبع اصلی طبقhelper شروع شد:125پیام/1096قطعه در4دسته؛120متن نسبت بهقدیم عوض شده،1989پیام باقی. QAمستقل64پیام،11اصلاح اتصال ویک اصلاح معناییِ تجهیز اعمال شد. draft/fit/runtimeهنوز بازند.

## اقدام بعدی

HANDOFF_V08_A2_20261103_FA.md وpolicyREADME را بخوان؛ check_helper_retranslation.py سپس progress.json: از0x1040..105F در دسته20..40پیام ادامه بده وتمام1989IDباقی و356UI را کامل کن. sourcehash/fragment/controls/liveinsert حفظ وreviewگوینده ثبت شود؛ بعدبازبینی، fit/buildتازه وQ10، سپسپچ. a2 وtranslations/fa ثابت‌اند.

## وضعیت متن

draft: 2114؛ completed: 0؛ missing: 0

## کنترل شروع

```bash
cd /workspace/zelda
python3 scripts/resume.py --check
python3 scripts/resume.py --task L13
```

## مراجع

- [دستور کلی](README_FA.md)
- [دفتر همهٔ تسک‌ها](tasks.json)
- [شرح پیشرفت](../PROGRESS_FA.md)
- [وضعیت پروژه](../../PROJECT_STATE.json)

وجود فایل خصوصی/گزارش قدیمی به‌معنی آزمون تازه نیست؛ مرحلهٔ L10 را دوباره اعمال نکنید.
