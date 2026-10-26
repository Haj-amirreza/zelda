# نقطهٔ ادامهٔ پروژه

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
- کامپایلر v2 برای ۱۰۸۹ پیام در حدود فعلی خروجی می‌دهد؛ ۶۰۶ پیام ویژگی پشتیبانی‌نشده و ۴۱۹ پیام محدودیت اندازه/چیدمان دارند. این تعداد هنوز به معنی ساخت/آزمون بانک ۱۰۸۹پیامی نیست. اطلس کاملِ سنجش ۲۴۹ شکل/۳۱۸۷۲ بایت است.
- ۳۵۶ برچسب رابط در قالب جداگانهٔ `translations/fa/ui-labels.json` پیش‌نویس و در `docs/MENU_INVENTORY_FA.md` به سورس/ابعاد واقعی متصل شده‌اند. هنوز هیچ‌یک داخل ROM نیست.

## حفظ کار و مسیرها

شاخهٔ اختصاصی پشتیبان: <https://github.com/Haj-amirreza/zelda/tree/codex/ootfa-progress>. کد، اسناد، پیش‌نویس‌ها و پچ نمونه را روی همین شاخه ذخیره کنید؛ `main` را تغییر ندهید. آخرین SHA واقعاً pushشده را با `git ls-remote` بررسی کنید، نه از متن گفتگو.

| مورد | مسیر |
| --- | --- |
| پایهٔ USA 1.0 | `private/base-us-10.z64`؛ MD5 `5bd1fe107bf8106b2ab6650abecd54d6` |
| پایهٔ PAL 1.1 | `private/base-pal-11.z64`؛ MD5 `d714580dd74c2c033f5e1b6dc0aeac77` |
| ROM نمونهٔ v1 | `private/ootfa-proof.z64`؛ SHA256 `eb9bc7accd49c7214907b5774093d776b754fa58253fbcccc03627103406a23f` |
| ROM مستقل v2 نام بازیکن | `private/ootfa-v2-name.z64`؛ SHA256 `d2ff16eb875c66558d24fcd19f76450251df784986cf3ed7e52a838a915428f5` |
| پچ قابل نگهداری در Git | `patches/ootfa-opening-proof-v0.1.bps` و JSON هم‌نام |
| پچ مستقل v2 | `patches/ootfa-native-name-v0.2.bps` و JSON هم‌نام؛ فقط روی اصل USA1.0 |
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

۲. ساخت و مشاهدهٔ `0x1095` انجام شده و پچ آن دقیقاً ROM را بازسازی می‌کند. نمونه را حفظ و ابتدا بانک بزرگ‌ترِ پیام‌های فعلاً پشتیبانی‌شده را در ROM/درخت **جداگانه** بسازید؛ ۱۰۸۹ شناسهٔ موفق در گزارش `preserve-newlines.json` مشخص‌اند. خروجی ساخته‌شده را دوباره از جدول relocateشده/DMA بخوانید و با stream هر پیام تطبیق دهید. این مرحله هنوز اجرا نشده است.

۳. بعد از ساخت IDO، CRC6105 و BPS round-trip، با ساعت frame و ۴MB مسیر آغاز و چند گفتگوی جدید را بررسی کنید. v1 و نمونهٔ نام v2 را بازنویسی نکنید. نام‌های هشت‌حرفی/مختلط و همهٔ fadeها/ترتیب نمایش هنوز آزمون جامع داخل بازی ندارند.

۴. درج عدد/زمان/امتیاز، آیکون، انتخاب‌ها، پیام زنجیره‌ای و حفظ رویداد را گسترش دهید. گزارش اندازهٔ تمام پیش‌نویس‌ها را تهیه کنید؛ ۲۱۱۴ چیدمان static را داخل RAM نگذارید.

۵. بازبینی زبانی/چیدمان تمام پیام‌ها، ترجمهٔ منوها و تصاویر، ذخیره/بارگذاری و پیشروی داستان، سپس آزمون واقعی Android/FZ و Windows را انجام دهید. نتیجهٔ Linux را جای آن‌ها ننویسید. تا آن زمان ROM را کامل معرفی نکنید.

آخرین آزمون ابزارها: ۸۰ تست Python در `tests/`، چهار تست generator در `native/oot_v2/`، هستهٔ C99 اصلی و runtime دقیق v2 گذشتند؛ بررسی مستقل ASan/UBSan نیز گذشت. خطای scanner کنترل QUICKTEXT که آرگومان SFX را opcode می‌گرفت، پیش از ROM نهایی اصلاح و دوباره ساخته شد. output generator نیز پیش از نوشتن از مسیرهای پایه/v1 محافظت می‌کند.
