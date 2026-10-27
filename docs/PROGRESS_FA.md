# نقطهٔ ادامهٔ پروژه

## جدیدترین مرحله — L10 و تطبیق یادداشت تحویل قبلی

کاربر یادداشت تحویل گفت‌وگوی قبلی را فرستاد. هدف N64/ROM اصلی پابرجاست؛ شاخهٔ remote هنگام بررسی روی `ef681dbc6eb50e2efa8ecd456a8e86e4c3842369` بود و به commit قدیمی 11200b0 برنگشتیم. ادعاهای RAQM در یادداشت قدیمی از فایل‌های خصوصی موجود عقب‌ترند؛ candidate ساخته‌شده موجود است ولی منبع و تصویر بازی هنوز دروازه‌اند.

**L10 انجام شد:** ۸۱ مورد از ۱۰۳ پیشنهاد helper + یک فاصلهٔ همراه در `0x103D:6`، جمعاً ۸۲ قطعه در ۷۶ پیام اصلاح شد؛ ۲۹ اصطلاح افزوده شد. ۲۰ اصلاح سبک خنده/جغد و دو مورد نام جابوجابو موکول شدند. گزارش: [L10_REVIEW_FA.md](L10_REVIEW_FA.md). همهٔ ۲۱۱۴ پیام همچنان draft هستند؛ اصلاح‌ها هنوز در ROMهای قبلی نصب نشده‌اند.

آزمون تازه: ۹۲ تست Python passed؛ کنترل/آیکون/درج/padding و source hashها بدون تغییر؛ fit پیش/پس هر دو ۱۰۸۹ با IDهای یکسان؛ صفر خطا و کاهش هشدار helper از ۴۱ به ۷. ۱۶ فایل ROM/پچ/metadata حفاظت‌شده با هش قبل برابرند. ROM تازه ساخته یا اجرا نشد.

پشتیبان مرحله در `private/checkpoints/L10-20261027/manifest.json` ثبت شد: آرشیو شواهد/نسخهٔ قبل و candidate با خواندن محتوا تأیید شد؛ برای ROM/دارایی‌های تغییرنکرده به snapshot مرحلهٔ M0 ارجاع می‌دهد. bundle و رسید SHA راه دور پس از commit در همین پوشه ثبت می‌شوند.

نکتهٔ تحویل دربارهٔ جوهر j و NAMEهای f/T با سورس v2 و proof خصوصی تطبیق یافت. **E09 پیش‌نیاز build تازهٔ موتور است**؛ ماتریس آزمون در [NATIVE_V3_INK_ACCEPTANCE.md](NATIVE_V3_INK_ACCEPTANCE.md) ثبت شد. این باگ در این مرحله اصلاح یا آزمون runtime نشده است.

**قدم بعدی دقیق: R01.** sourceهای `stream_v3.py`، `ui_font_raqm.py`، adapterها و تست‌های مفقود را در تاریخچه/ref/آرشیوها جست‌وجو کنید؛ بازیابی دقیق را با هش manifest ثابت کنید، و در صورت نبود منبع از v2 با نام/هش تازه بازسازی کنید. E09 پیش از ROM بعدی الزامی است. L11/L12 برای تصمیم‌های سبکی و بازبین انسانی می‌تواند مستقل پیش برود. L10 دوباره اجرا نشود؛ candidate و گزارش‌ها در `private/reviews/L10-20261027/` محفوظ‌اند.

---

## ادامهٔ فعال — ممیزی و برنامهٔ ۲۰۲۶-۱۰-۲۷ UTC

مرجع اجرای تازه [EXECUTION_PLAN_FA.md](EXECUTION_PLAN_FA.md) است؛ [COLLABORATION_FA.md](COLLABORATION_FA.md) قالب کمک کاربر/ابزارهای دیگر را دارد. شرح و قدم‌های قدیمی پایین برای حفظ سابقه‌اند؛ این بخش و `PROJECT_STATE.next_step` اولویت دارند.

- آخرین سابقهٔ راه دور `11200b05c45d79be45fc649cc4467deb10ed5931` دریافت و شاخهٔ محلی `codex/ootfa-progress` از آن ساخته شد؛ `work` و `main` دست‌نخورده‌اند. helper در `/workspace/ootfa-helper` با commit `d03f657a524edcfa711e114a829c90aa1c49872a` خوانده شد؛ فایل‌هایش تغییر نکردند.
- هش پایه‌ها، ROMهای ثبت‌شده و پچ‌ها تطبیق یافت؛ اختلاف bundle در checkout قدیمی از به‌روز نبودن state بود و ثبت تازهٔ راه دور آن را توضیح داد. `git bundle verify` و اعتبارسنجی هش/اندازهٔ آرشیو قدیمی گذشت.
- چهار درخت build در `/tmp` اکنون غایب‌اند؛ `private/builds/oot-v2-ui`، `oot-v2-ui-raqm` و درخت ناقص `oot-v3` وجود دارند. بازیابی/ساخت مجدد این جلسه انجام نشد.
- سورس‌های `stream_v3.py`، `native/oot_v3/prepare.py`، `ui_font_raqm.py` و `native/ui_adapter_raqm/build_raqm.py` غایب‌اند. cache بایت‌کد و داده‌های خصوصی باقی مانده‌اند؛ «توسعه شروع شده» در گزارش قبلی به معنی سورس قابل‌بازتولید فعلی نیست. v3 موفق ساخته نشده و گزارش ۱۳۱۹پیامی آن فقط آزمایش compiler است.
- ROM خصوصی RAQM با ۳۴ برچسب و SHA256 `eea271f074a79b2ab5901d4ce6790fd0d542224f827538b58795ae3bd10df126` موجود است؛ هش ROM/manifest/readback با build record تطبیق یافت. گزارش پیشین ساخت و بازخوانی را ثبت کرده، ولی readback این جلسه دوباره اجرا نشده و تصویر داخل بازی این نسخه تأیید نشده است. خروجی ۲۹برچسبی قبلی محفوظ می‌ماند.
- نتیجهٔ تازه: ۹۲ تست Python اصلی passed؛ v2 دارای ۹ تست، **۸ passed و ۱ skipped** به علت نبود درخت pristine؛ سه تست UI passed؛ C99 strict هسته و runtime v2 passed. helper: شانزده تست Python passed؛ lint تازه صفر خطا/۴۱ هشدار/۵۳۵ اطلاع. تست مرورگری Node با `spawnSync python3 EPERM` مسدود شد؛ خرابی محصول اثبات نشده و passed هم نیست. هیچ ROM تازه یا آزمون تازهٔ emulator/Android/Windows در این جلسه انجام نشد.
- پشتیبان خصوصی جدید در `private/checkpoints/planning-2026-10-27/` شامل snapshot خصوصی به‌جز checkpointهای قبلی است؛ آرشیو قدیمی جدا حفظ می‌شود. snapshot دارای ۲٬۲۹۳٬۲۰۵٬۱۷۲ بایت است؛ SHA256 در manifest ثبت و gzip CRC/خواندن ساختار ۲۴۵٬۳۳۷ عضو کنترل شد. cacheهای بایت‌کدِ بیرون private برای بازیابی سورس و کپی سورس helper هم جدا آرشیو شدند. bundle کد بعد از commit کنار این‌ها ثبت می‌شود. نسخهٔ خصوصی محلی است و روی GitHub آپلود نمی‌شود.
- کاربر همین جلسه دسترسی به دو گوشی/شبیه‌ساز و Windows را تأیید کرد؛ ROM+پچ مسیر ترجیحی است، APK/EXE فقط در صورت نیاز بررسی می‌شود. Notion Business trial، Gemini Pro، Claude رایگان و Qwen/Z.ai برای کمک دستی اعلام شدند؛ خرید تازه لازم نیست و ارسال خودکار داده به آن‌ها انجام نشده است. تقسیم کار در COLLABORATION ثبت شد.

**قدم بعدی: L10 از برنامهٔ جاری.** پیشنهادهای ۱۰۲تایی consistency و یک kokiri-review را از helper پین‌شده روی پوشهٔ تازهٔ `private/reviews/L10-.../` اعمال و diff/کنترل ساختاری بررسی کنید؛ فقط اصلاح‌های پذیرفته‌شده را وارد draftها کنید و checkpoint بگیرید. هم‌زمان با بازبینی کاربر، R01 برای بازیابی/بازسازی سورس RAQM و v3 پیش برود؛ هیچ کار نیمه‌تمام صرفاً از گزارش یا `.pyc` کامل فرض نشود. اولین تغییر موتور پس از G0، SHIFT/E10 است.

---

هدف، ترجمهٔ کامل Ocarina of Time اصلی N64 به فارسی روان، با نام‌های آشنا، فونت وزیرمتن و موتور بومی RTL است. خروجی برای **اندروید/M64Plus FZ** و **ویندوز/Project64 یا Mupen64Plus** در نظر گرفته می‌شود. کاربر خواسته لینک ROM **بعداً** داده شود و هر مرحله ذخیره شود. ROM فعلی هنوز فقط نمونهٔ آغاز بازی است.

## وضعیت واقعی

- ROMهای ارسالی کاربر، USA 1.0 و PAL 1.1، دریافت و با هش اصلی تطبیق داده شدند؛ اصل‌ها تغییر نکرده‌اند.
- سورس zeldaret/oot در commit `14759abf9abb4295de142cdc1452998630ea70fb` پین شده است. بازسازی و فشرده‌سازی پایه بایت‌به‌بایت با ROM آمریکا برابر شد. **هر دو گزینهٔ `VERSION=ntsc-1.0 REGION=US` لازم‌اند.**
- ۲۱۱۵ رکورد استخراج و همگی بدون تغییر بایت decode/encode شدند؛ ۲۱۱۴ قابل‌ترجمه و یک رکورد داخلی است. بانک پیام حدود ۴۰۳۵۵ کلمه، ۲۰۶ درج پویا و ۲۹۰ آیکون دکمه دارد.
- **پیش‌نویس هر ۲۱۱۴ پیام** در ۹ فایل ترجمه موجود است. همگی `draft` هستند؛ شمار متن ترجمه‌شده، شمار پیام فارسی داخل ROM نیست. بازبینی زبانی، کنترل اندازه و آزمون داخل بازی باقی است. منوها و تصاویر نوشتاری نیز کار جداگانه دارند.
- پچ عربی روی PAL 1.1 اعمال و بررسی شد: فایل `code` بدون تغییر است، متن عربی در بانک فرانسوی و فونت جانشین آماده قرار دارد. سورس/مجوز همراه آن نبود؛ موتور مستقل RTL فرض نشده است.
- ابزار مستقل اتصال حروف/bidi، اطلس I4 وزیرمتن، هستهٔ C99، codec پیام، CRC6105 و BPS با آزمون ساخته شده‌اند. فونت OFL دست‌نخورده است.
- **نسخهٔ بومی v1:** هفت پیام، نوزده صفحه، ۱۷۴ شکل حرف؛ با IDO اصلی داخل ROM ساخته شد. CRC6105 و دوربرگردان پچ تأیید شدند. پچ بهینهٔ حدود ۱٫۵MB در `patches/` برای حفظ checkpoint قرار دارد؛ نسخهٔ کامل نیست.
- Mupen64Plus 2.6/Rice/Linux/Xvfb/Mesa، ساخت ذخیرهٔ جدید و متن فارسی داخل بازی را نشان داد. مشاهدهٔ تصویری شامل روایت کوکیری، فراخوان ناوی و یک صفحهٔ بعدی درخت دکو است. گذار تا گفتگوی انگلیسیِ دارای نام بازیکن هم انجام شد.
- آزمون حافظهٔ استاندارد **۴MB** و ۸MB در مقدمه انجام شد. ورودی با ساعت frame اصلی در `proof-frame-clock-02` واقعاً ذخیره ساخت و جلو رفت. این نتیجه، آزمون کامل بازی یا اجرای برنامه‌های Android/Windows نیست.
- **v2 ساخته و داخل بازی مشاهده شد:** ROM مستقل `private/ootfa-v2-name.z64` فقط `0x1095` را تغییر می‌دهد. هر دو صفحهٔ فارسی با نام واقعی K، رنگ قرمز/آبی، بخشی از نمایش تدریجی و پیشروی به گفتگوی بعدی در Linux/Rice/۴MB دیده شدند. نام از SRAM با checksum معتبر هم تأیید شد. این ROM شامل هفت پیام نمونهٔ v1 نیست؛ این دو آزمایش را روی هم پچ نکنید.
- **بانک ۱۰۸۹پیامی ساخته شد:** ROM مستقل `private/ootfa-v2-supported.z64` با ۱۳۹۸ صفحه، اطلس ۲۴۸ شکل/۳۱۷۴۴ بایت و CRC صحیح ساخته شد. هر ۱۰۸۹ stream از ROM واقعی بازخوانی و تطبیق یافت؛ ۱۰۲۵ پیام دیگر، فونت اصلی، بانک ژاپنی و staff دست‌نخورده‌اند. ۶۰۶ پیام ویژگی پشتیبانی‌نشده و ۴۱۹ پیام محدودیت اندازه/چیدمان دارند. شش صفحهٔ `0x1095`، `0x1096` و `0x1000` در Linux/Rice/۴MB دیده شدند؛ همهٔ ۱۰۸۹ پیام آزمون داخل بازی ندارند.
- ۳۵۶ برچسب رابط در قالب جداگانهٔ `translations/fa/ui-labels.json` پیش‌نویس و به سورس/ابعاد واقعی متصل‌اند. از آن‌ها ۲۹ بافت ساده در ROM مستقل `private/ootfa-v2-ui.z64` همراه با همان بانک ۱۰۸۹پیامی نصب شد. عنوان انتخاب ذخیره، چند دکمه و «نام/تأیید» در Linux/Rice/۴MB دیده شدند؛ بیشتر UI و صفحه‌کلید هنوز اصلی‌اند. پنج برچسب سادهٔ دارای علامت ترکیبی هنوز توسط رسترایزر رد می‌شوند.

## حفظ کار و مسیرها

شاخهٔ اختصاصی پشتیبان: <https://github.com/Haj-amirreza/zelda/tree/codex/ootfa-progress>. کد، اسناد، پیش‌نویس‌ها و پچ نمونه را روی همین شاخه ذخیره کنید؛ `main` را تغییر ندهید. آخرین SHA واقعاً pushشده را با `git ls-remote` بررسی کنید، نه از متن گفتگو.

| مورد | مسیر |
| --- | --- |
| پایهٔ USA 1.0 | `private/base-us-10.z64`؛ MD5 `5bd1fe107bf8106b2ab6650abecd54d6` |
| پایهٔ PAL 1.1 | `private/base-pal-11.z64`؛ MD5 `d714580dd74c2c033f5e1b6dc0aeac77` |
| ROM نمونهٔ v1 | `private/ootfa-proof.z64`؛ SHA256 `eb9bc7accd49c7214907b5774093d776b754fa58253fbcccc03627103406a23f` |
| ROM مستقل v2 نام بازیکن | `private/ootfa-v2-name.z64`؛ SHA256 `d2ff16eb875c66558d24fcd19f76450251df784986cf3ed7e52a838a915428f5` |
| ROM بانک پشتیبانی‌شده | `private/ootfa-v2-supported.z64`؛ SHA256 `5d3ed8e619d806a645f97725567a8ad40793a2f5d8cdeb28e3628d09cb983d7d` |
| ROM با منوهای سادهٔ فارسی | `private/ootfa-v2-ui.z64`؛ SHA256 `355761875460d8ea59c2fd1d43f8b64e596e93e6d3fc31dfbeb46fea0d07dec6` |
| پچ قابل نگهداری در Git | `patches/ootfa-opening-proof-v0.1.bps` و JSON هم‌نام |
| پچ مستقل v2 | `patches/ootfa-native-name-v0.2.bps` و JSON هم‌نام؛ فقط روی اصل USA1.0 |
| پچ بانک پشتیبانی‌شده | `patches/ootfa-supported-bank-v0.3.bps`؛ فقط روی اصل USA1.0 و بدون انباشتن پچ‌های دیگر |
| پچ نمونهٔ UI | `patches/ootfa-ui-sample-v0.4.bps`؛ فقط روی اصل USA1.0؛ نسخهٔ کامل نیست |
| گزارش ساخت | `private/baseline-build.json` و `private/ootfa-proof-build.json` |
| فهرست منبع خصوصی | `private/messages-catalog.json` |
| اتصال محدود v1 | `native/oot_adapter/` |
| اتصال جدید v2 | `native/oot_v2/`؛ generator، include، آزمون‌ها و README |
| ترجمه‌ها و واژه‌نامه | `translations/fa/`؛ `glossary.json` فایل قطعه‌های ترجمه نیست |
| شواهد مشاهده‌شده | `private/emulator/persian-validation.json` |
| آزمون ساعت frame | `private/emulator/runs/proof-frame-clock-02/evidence.json` |
| شواهد مشاهدهٔ نام در v2 | `private/emulator/v2-validation.json` و `runs/v2-name-01/evidence.json` |
| گزارش ساخت v2 | `private/ootfa-v2-build.json` و لاگ‌های ساخت/فشرده‌سازی |
| گزارش اندازهٔ کل ترجمه‌ها | `private/native-stream-v2/corpus-fit/` و خلاصهٔ عمومی `docs/NATIVE_V2_COMPILER.md` |
| ساخت/بازخوانی ۱۰۸۹ پیام | `private/ootfa-v2-supported-build.json` و `private/ootfa-v2-supported-readback.json` |
| شواهد بانک بزرگ‌تر | `private/emulator/v2-supported-validation.json`؛ اجرای `v2-supported-01` |
| آزمون پیشروی بیشتر | `private/emulator/runs/v2-supported-02/`؛ وجود evidence و تصاویر بررسی شود |
| ابزار بازسازی بانک | `native/oot_v2/build_supported.py` و `supported-ids.json`؛ ۱۰۸۹ ID و هش انتخاب در Git حفظ شده‌اند |
| بافت‌ساز و اتصال UI | `src/ootfa/ui_font.py` و `native/ui_adapter/` |
| شواهد ساخت و مشاهدهٔ UI | `private/ootfa-v2-ui-build.json`، `private/ootfa-v2-ui-readback.json`، `private/emulator/v2-ui-validation.json` |
| launcher و ورودی مستقل | `scripts/emulator_check.py` و `native/scripted_input.c` |
| ورودی آزموده‌شده با frame | `examples/new-game-frame-input.txt` |
| ورودی قدیمی بر حسب poll | `examples/new-game-input.txt` |
| ابزار ساخت محلی | `private/toolchain/activate.sh` |
| درخت ساخت بی‌تغییر | `/tmp/zelda-oot-reference` |
| درخت نمونهٔ v1 | `/tmp/zelda-oot-persian` |
| درخت جداگانهٔ v2 | `/tmp/zelda-oot-v2`؛ نمونهٔ نام بازیکن ساخته‌شده |
| آرشیو پایه و v1 | `private/checkpoints/oot-build-trees.tar.gz`؛ ۱٬۳۰۶٬۰۹۴٬۴۶۸ بایت |

`private/` و فایل ROM در Git نیستند. روی دیسک محیط نگهداری می‌شوند؛ پشتیبان گیت‌هاب به‌تنهایی اصل بازی و همهٔ فایل‌های خصوصی را حفظ نمی‌کند. پچ نسخهٔ v1 با اصل USA 1.0 می‌تواند نمونه را بازسازی کند. وعدهٔ ذخیرهٔ نامحدود ابری یا آپلود خصوصی انجام‌نشده ندهید.

هر مرحلهٔ مهم: `.venv/bin/python scripts/checkpoint.py` را اجرا کنید، این سند/دفتر مرحله‌ها را به‌روز کنید، فایل‌های مجاز را commit و به شاخهٔ اختصاصی push کنید. وضعیت JSON با هش‌ها نوشته و در `private/checkpoints/events.jsonl` نیز با fsync ثبت می‌شود. پس از push، SHA سرور را کنترل کنید. از Git bundle محلی نیز می‌توان برای حفظ تاریخچه استفاده کرد؛ این جای push تأییدشده را نمی‌گیرد.

در ازسرگیری اخیر، `/workspace` باقی ماند اما درخت‌های `/tmp` پاک شدند. هر دو درخت پایه و v1 با بررسی هش و اندازه از آرشیو بازگردانی شدند. برای اعتبارسنجی آرشیو:

```bash
.venv/bin/python scripts/restore_builds.py
# فقط وقتی هر دو درخت پایه و v1 غایب‌اند:
.venv/bin/python scripts/restore_builds.py --restore
```

اسکریپت در صورت وجود هر کدام از دو مقصد، از بازنویسی خودداری می‌کند. درخت v2 جزو این آرشیو قدیمی نیست.

## آزمون و ساخت

از checkout موجود استفاده کنید؛ worktree لازم نیست. ابزارها محلی‌اند و نیازی به نصب root نیست. proxy و TLS/checksum/signature را حفظ کنید.

```bash
cd /workspace/zelda
UV_CACHE_DIR=/workspace/.cache/uv uv sync --frozen --extra n64
.venv/bin/python -m unittest discover -s tests -v
cc -std=c99 -Wall -Wextra -Werror -pedantic native/ootfa_renderer.c native/test_renderer.c -o /tmp/ootfa-renderer-tests
/tmp/ootfa-renderer-tests
.venv/bin/python scripts/build_native.py
.venv/bin/ootfa translation-check private/messages-catalog.json translations/fa/items-0001-0064.json translations/fa/kokiri-1000-106f.json translations/fa/kokiri-1070-10df.json translations/fa/rest-01.json translations/fa/rest-02.json translations/fa/rest-03.json translations/fa/rest-04.json translations/fa/rest-05.json translations/fa/rest-06.json

source /workspace/zelda/private/toolchain/activate.sh
cd /tmp/zelda-oot-persian
make VERSION=ntsc-1.0 REGION=US COMPARE=0 N_THREADS=4 -j4
make compress VERSION=ntsc-1.0 REGION=US COMPARE=0 N_THREADS=4 -j4
```

`COMPARE=0` فقط مقایسه با ROM بی‌تغییر را برای تغییر عمدی غیرفعال می‌کند. پرچم‌های سراسری کامپایل را تغییر ندهید و آبجکت ناسازگار را دوباره مصرف نکنید. نسخهٔ پایه را دست‌نخورده نگه دارید.

اجرای مشاهده‌شده، با پوشهٔ خروجی جدید:

```bash
cd /workspace/zelda
.venv/bin/python scripts/emulator_check.py private/ootfa-proof.z64 \
  private/emulator/runs/NEW-FRAME-RUN \
  --frames 4000,4800,6000,6500,7000,8000,9000,10000,11000,12000,13000,14000 \
  --input-script examples/new-game-frame-input.txt --input-clock frames \
  --set 'Core[DisableExtraMem]=True' --timeout 300
```

عنوان/فریم غیرسیاه به‌تنهایی صحت فارسی را اثبات نمی‌کند؛ تصاویر را ببینید. Glide64mk2 در این راه‌اندازی خروجی سیاه داد و پذیرفته نشد. پس‌زمینهٔ خاکستری صحنهٔ ناوی در اصل نیز دیده شد؛ خطای فارسی‌سازی فرض نشود. صدا، اجرای مستقیم FZ/ویندوز و تمام بازی هنوز تأیید نشده‌اند.

## قدم بعدی دقیق

۱. وضعیت واقعی درخت‌های بازگردانی و خروجی عامل‌ها را بررسی کنید. در v2، کامپایلر `src/ootfa/stream.py` و اتصال `native/oot_v2/` با پروتکل مشترک کار می‌کنند؛ کار ناتمام را از فایل‌ها ادامه دهید.

۲. ساخت و بازخوانی بانک ۱۰۸۹پیامی انجام شده و پچ مستقل آن دقیقاً ROM را بازسازی می‌کند. `build_supported.py` انتخاب را از فهرست دارای هش در Git بازمی‌سازد؛ گزارش خصوصی اگر موجود باشد باید همان هش را داشته باشد. parser پیام‌های جفت `DEFINE_MESSAGE_JPN/NES` اصلاح و آزمون شد؛ runtime مشاهده‌شده تغییر نکرد. بافر DMA بزرگ‌ترین پیام ۱۲۷۶ از ۱۲۸۰ بایت است. این حد را در گسترش بعدی رد نکنید.

۳. ساخت ترکیبی ۲۹ بافت سادهٔ UI در `private/ootfa-v2-ui.z64` انجام شده؛ درخت ماندگار آن `private/builds/oot-v2-ui` است. هر ۲۹ بافت از DMA939 و offsetهای XML بازخوانی شد؛ سایر بایت‌های title_static و ۱۵۰۸ فایل غیر UI با بانک قبلی یکسان‌اند. چند برچسب واقعاً تصویری دیده شدند؛ تکمیل همهٔ حالت‌های منو، علامت‌های ترکیبی و صفحه‌کلید هنوز باقی است. نمونه‌های قبلی را حفظ کنید.

آزمون ورودی طولانی‌تر `examples/new-game-frame-input-extended.txt` در `v2-supported-02` گفتگو را بست و به کنترل عادی لینک در خانه رسید؛ حرکت با stick در تصاویر دیده شد. همان مسیر در پایهٔ اصلی نیز اجرا و دکمه‌های سادهٔ HUD در هر دو یکسان دیده شدند. نام‌های هشت‌حرفی/مختلط، ذخیره/بارگذاری پیشرفت و همهٔ fadeها هنوز آزمون جامع داخل بازی ندارند.

۴. درج عدد/زمان/امتیاز، آیکون، انتخاب‌ها، پیام زنجیره‌ای و حفظ رویداد را گسترش دهید. گزارش اندازهٔ تمام پیش‌نویس‌ها را تهیه کنید؛ ۲۱۱۴ چیدمان static را داخل RAM نگذارید.

۵. بازبینی زبانی/چیدمان تمام پیام‌ها، ترجمهٔ منوها و تصاویر، ذخیره/بارگذاری و پیشروی داستان، سپس آزمون واقعی Android/FZ و Windows را انجام دهید. نتیجهٔ Linux را جای آن‌ها ننویسید. تا آن زمان ROM را کامل معرفی نکنید.

آخرین آزمون ابزارها: ۹۲ تست Python در `tests/`، ۹ تست generator/recovery در `native/oot_v2/` و ۳ تست اتصال UI گذشتند. هستهٔ C99 و runtime دقیق v2 و بررسی مستقل ASan/UBSan نیز گذشتند. خطای scanner کنترل QUICKTEXT و parser پیام‌های جفت JPN/NES پیش از خروجی‌های نهایی اصلاح و دوباره ساخته شدند. هر اجرای harness اکنون پلاگین `.so` خودش را دارد تا فایل mmapشدهٔ اجرای هم‌زمان بازنویسی نشود.

دستگاه‌های اعلام‌شده: Nothing Phone3a و Samsung GalaxyA02s؛ نسخهٔ دقیق Android/شبیه‌ساز و Windows هنوز معلوم نیست. ترجیح کاربر تازه‌ترین نسخهٔ موجود و Project64 یا گزینهٔ سازگار است. برآورد داده‌شده: ۱–۳ روز کار فعال برای نمونهٔ گسترده‌تر و ۲–۴ هفته کار فعال برای نسخهٔ کامل بازبینی/آزموده؛ تخمین است و موعد قطعی یا وعدهٔ اجرای دائمی پس‌زمینه نیست.

## مرحلهٔ تازه در جریان

checkpoint پایدار بانک ۱۰۸۹پیامی و ۲۹ منو در commit `72bed0516f930fa059b3dd5cbef1d3a0b1a15437` روی شاخهٔ اختصاصی push و از سرور تأیید شد. تنظیمات بازاستفادهٔ محیط نیز با همین commit، install_script و start_skill ذخیره شد؛ Publish از تنظیمات محیط هنوز کار کاربر است و انجام‌شده فرض نشود.

پس از این نقطه، توسعه در فایل‌های **جدید** `src/ootfa/stream_v3.py` و `native/oot_v3/` برای SHIFT، آیکون کنترلر و ITEM_ICON آغاز شده است. تا وجود build record، ROM یا آزمون واقعی را برای v3 فرض نکنید. موتور/خروجی‌های v2 دست‌نخورده بمانند. کامپایلر و runtime باید پروتکل دقیق را مشترک کنند و cache120، raw1280 و decoded200 را حفظ کنند.

مسیر مجزای `src/ootfa/ui_font_raqm.py` برای پشتیبانی علامت ترکیبی پنج برچسب ساده در حال بررسی است؛ RAQM در Pillow موجود است. خروجی ۲۹برچسبی قبلی تغییر نمی‌کند؛ ۳۴ برچسب جدید باید با داده/manifest و آزمون جداگانه ساخته شوند. این مرحله هنوز نصب/آزمون داخل ROM ندارد.
