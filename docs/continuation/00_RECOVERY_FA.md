# بازیابی و تثبیت — R00 تا R03

> ادامهٔ چت اصلی: R01 با source و آزمون ماندگار کامل شد؛ فعال فعلی E09 است. R02 در snapshot این محیط از همان آرشیو معتبر بازیابی و هش‌ها تطبیق یافت؛ source pristine دوباره build نشد. ورودی۳۴تایی در `private/ui-font/sample-20261030-raqm` بازتولید شده است؛ مسیر خصوصی قدیمی تحویل اینجا غایب بود. شرح فعلی: [گزارش نمونه](../SAMPLE_20261030_BUILD_FA.md). راهنماهای جست‌وجوی source پایین، تاریخی‌اند و تکرار نشوند.

> آخرین وضعیت ۳۰ اکتبر: [تحویل به چت اصلی](../HANDOFF_MAIN_CHAT_2026-10-30_FA.md). source R02 آماده و WIP سایه/guard ذخیره شده، ولی fixture C و آزمون‌ها هنوز تکمیل نیستند؛ قبل از generate آن را رفع کنید.

> به‌روزرسانی ۲۸ اکتبر: sourceهای تازه با provenance بازسازی ذخیره شده‌اند؛ شرح source غایب در بخش‌های قدیمی، خط مبنای تاریخی است. وضعیت و اقدام دقیق فعلی در [سند توقف](../PAUSE_2026-10-28_FA.md) است. هیچ ROM تازه یا پذیرش کامل E09/R03 وجود ندارد.

## هدف و وضعیت

هدف، ادامه از منبع قابل‌بررسی و قابل‌ساخت است. R00 و L10 انجام شده‌اند. تسک بعدی **R01** است. چهار source اصلی v3/RAQM و تست‌های مرتبط غایب‌اند؛ cacheها، گزارش ۱۳۱۹پیامی و candidate خصوصی ۳۴برچسبی موجودند. هیچ‌کدام به‌تنهایی source بازیابی‌شده یا ROM موفق v3 نیستند.

مبدأ اصلی فعلی commit ثبت‌شده در Git است؛ به 11200b0 قدیمی برنگردید. `git status`، گزارش L10 و state را بخوانید؛ اصلاح‌های L10 قبلاً وارد draftها شده‌اند و نباید دوباره اعمال شوند. نمونه‌های قدیمی به ترجمهٔ پیش از L10 تعلق دارند.

## R00 — انجام‌شده؛ فقط کنترل شروع

`python3 scripts/resume.py --check`، `git status --short --branch` و در صورت دسترسی شبکه `git ls-remote origin refs/heads/codex/ootfa-progress` را بررسی کنید. تغییر کاربر/remote را حفظ کنید؛ reset، force-push و merge خودکار نکنید. کمک‌مخزن روی `d03f657a524edcfa711e114a829c90aa1c49872a` بررسی شده؛ در صورت نسخهٔ تازه ابتدا diff.

## R01 — قدم‌های بازیابی source

1. قبل از دست‌زدن به cache و خروجی‌ها، وجود/هش manifestهای M0 و L10 و bundle را بررسی کنید. آرشیوهای قبلی بازنویسی نشوند.
2. تاریخچه و فایل‌های موجود را فقط بخوانید:

```bash
git log --all --oneline -- src/ootfa/stream_v3.py src/ootfa/ui_font_raqm.py native/oot_v3 native/ui_adapter_raqm tests/test_stream_v3.py tests/test_ui_font_raqm.py
rg --files --hidden --no-ignore src native tests scripts docs private/native-stream-v3 private/ui-font private/v3-incomplete-before-ink-fix
git bundle verify private/checkpoints/L10-20261027/project-688e6fb.bundle
```

3. فایل‌های مورد جست‌وجو: `stream_v3.py`، `ui_font_raqm.py`، `native/oot_v3/{prepare.py,build.py,ootfa_v3_runtime.inc,supported-ids.json}`، `native/ui_adapter_raqm/build_raqm.py` و source تست‌ها. `.pyc` فقط سرنخ است؛ اجرای cache ناشناخته یا نامیدن آن به‌عنوان source مجاز نیست.
4. مراجع باقی‌مانده: `private/native-stream-v3/corpus_fit.py`، `corpus-fit/`، سه example، `private/ootfa-v3-name-extent-proof.json`، build/readback/manifestهای RAQM و candidate ROM. log صفر بایت و `planned-not-generated` در v3 را شکست‌خورده/ناتمام ثبت کنید.
5. هر source پیدا‌شده با hash موردانتظار manifest مقایسه شود. RAQM generator مورد انتظار: `0fe31472f8da254a68eeb876e19b1630f677293f1a427f762e90ef06596da343`؛ adapter: `2a83378c8b9e083f7eab6b9580ec615ef8663a45a95a7828f055c00a06016253`.
6. اگر source دقیق پیدا نشد، تصمیم «بازسازی تازه از v2» را ثبت کنید؛ API/فرمت stream و تست‌ها را به‌صورت source جدید بنویسید. خروجی قبلی فقط مرجع مقایسه است. منبع و هش تازه، بدون ادعای بازیابی بایت‌به‌بایت، ثبت شود.
7. نتیجهٔ جست‌وجو، موجود/غایب، hash و اولین فایل قابل‌پیاده‌سازی در گزارش R01 خصوصی/عمومیِ بدون دارایی ثبت شود. checkpoint بگیرید **قبل از build**.

پذیرش R01: source و تست قابل‌نگهداری، قرارداد مشترک compiler/runtime و provenance روشن. ساخت v3 و رفع E09 تسک‌های جدا هستند؛ R01 با cache یا صرف فایل‌سازی صوری completed نمی‌شود.

## R02 — درخت ساخت ماندگار

اصل `private/base-us-10.z64`، اندازه ۳۳۵۵۴۴۳۲ و SHA256 برابر `c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506` است. اصل‌ها تغییر نکنند. آرشیو قدیمی شامل پایه/v1 است، نه v3؛ چهار مسیر `/tmp` قبلاً غایب بودند.

```bash
.venv/bin/python scripts/restore_builds.py
mkdir -p private/builds/restored-reference-01
.venv/bin/python scripts/restore_builds.py --restore --destination private/builds/restored-reference-01
```

دستور restore فقط اگر **هر دو** مقصد `zelda-oot-reference` و `zelda-oot-persian` در آن پوشه غایب باشند اجرا شود. مقصدهای موجود بازنویسی نشوند. پس از بازیابی revision، هش source و پایه را کنترل و مسیر ماندگار تازه را در state ثبت کنید. ابزار generator قدیمی ممکن است `/tmp` انتظار داشته باشد؛ قبل از اجرا پارامتر/مسیر آن را مستند اصلاح کنید، نه اینکه درخت موجود را جابه‌جا یا بازنویسی کنید.

فعال‌سازی ابزار در صورت موجودبودن: `source private/toolchain/activate.sh`. build اصلی با **هر دو** `VERSION=ntsc-1.0 REGION=US` است؛ برای تغییر عمدی `COMPARE=0`. flags و آبجکت ناسازگار را مخلوط نکنید. R02 با verify آرشیو به‌تنهایی completed نیست؛ درخت و پیش‌نیاز واقعاً قابل استفاده باشند.

## R03 — بازتولید RAQM

candidate موجود: `private/ootfa-v2-ui-raqm.z64`، SHA256 `eea271f074a79b2ab5901d4ce6790fd0d542224f827538b58795ae3bd10df126`. گزارش قدیمی می‌گوید ۳۴ بافت readback شده؛ **تست تازه و مشاهدهٔ بازی هنوز باقی است**.

بعد از R01/R02، generator متن منطقی را مستقیماً با RAQM رندر کند؛ shaping/bidi دستی دوباره اعمال نشود. خروجی جدید در مسیر تازه؛ پنج علامت ترکیبی حذف نشوند. PNG/IA، ابعاد، stride، manifest و مقایسه با مرجع ۳۴تایی ثبت شوند. سپس build مستقل و readback، حفاظت بانک ۱۰۸۹تایی و فایل‌های غیر UI، CRC و مشاهدهٔ تمام حالت‌های تازه. دستور generator غایب تا زمان بازیابی وجود ندارد؛ از روی نام فایل حدس نزنید.

## ذخیره و ادامه

کارت R01/R02/R03 و این راهنما پس از هر نتیجهٔ جست‌وجو یا مرحلهٔ generate/build/verify به‌روز شود. فرمان بعدی با مسیر دقیق و مقصد تازه نوشته شود. از [روال ذخیره](README_FA.md) پیروی کنید؛ E09 در [راهنمای موتور](02_ENGINE_FA.md) پیش از ROM تازه الزامی است.
