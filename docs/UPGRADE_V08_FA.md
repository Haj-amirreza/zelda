> **به‌روزرسانی قطعی:** a2 ساخته و بوت/نام محدود آن مشاهده شد؛ درخواست تازه بازترجمهٔ helper است. ابتدا [راهنمای جاری](HANDOFF_V08_A2_20261103_FA.md) را بخوانید. متن زیر تاریخچهٔ پیش از این نتیجه است.

# ارتقای v0.8؛ نقطهٔ ادامهٔ کار فعال

درخواست تازه: موتور RTL و فارسی بهتر، نام فارسی قابل‌ذخیره، حروف متصل از جملهی،
فونت خواناتر، عنوان آغاز و نوشته‌های تصویری دکمه‌ها/منوها؛ افزایش حجم در صورت نیاز
مجاز است. v0.7 با هشf4190961… ثابت می‌ماند. **هنوز ROM یا پچv0.8 وجود ندارد.**

## بخش‌های ذخیره‌شده

- `src/ootfa/shaping_v2.py` و `font_profile_v2.py`: API نسخه‌دار، مقایسه با HarfBuzz،
  تبدیلى/ي/ك، رفع شکلِ فاقد glyph برایۀ، حفظ نیم‌فاصله. اتصالِی در تمام11063قطعهٔ
  فعلی با مرجع درست بود؛ ادعای خرابی عمومیی نکنید. پیشنهاد واقعی12ppem/gamma0.8
  است: شدت جوهر کمی بیشتر، همان پیکسل‌های غیرصفر/حدود/advance. نه کشیدن هندسی حروف.
- `src/ootfa/stream_v4.py`، `numeric_runs.py` و `native/oot_v6/`: fork مستقل برای
  TOKENS/TIME/POINTS/FISH_INFO/RACE_TIME/MARATHON_TIME/HIGHSCORE و سرصفحهٔ OCARINA.
  197تست اصلی،26nativev6،6نام و9عنوان بدونskip گذشتند؛ handler واقعی عدد
  در C99/ASan با مقدار/بافر مرزی آزموده شد. source/footer عدد و reserve پیکسل باید پیش از build تأیید شوند. pins ساخت
  اکنون با fit کامل و2112ID پین شده‌اند؛ قبل از build، snapshot source حفظ شود.
- `src/ootfa/ui_textures_v2.py` و `native/ui_textures_v2/`:284برچسب/286بافت تازه،
  candidate `private/ui-v08-expanded-a2`؛ manifestSHA
  `a458da4897babf55a83a50fdefdd48dcbf6f07d1ed99df188731749f0746253f`.
  همه29عملکرد، ناوی، pause/save/GameOver،123نام وسیله،34نقشه،57مکان و26عنوان/طبقه.
  converter هر286بافت برابر و11تست passed. چهار عنوان سنگی pause، برچسب8pxموقعیت و
  یک placeholder خالی صریحاً بیرون‌اند؛ donor نامناسب تصویر زمینه را خراب می‌کند.
- `native/title_fa_v1/`: عنوان فارسی، زیرعنوان، Start و نبود دسته،15بافت و9تست.
  candidate `private/title-v08-ready-r2`؛ manifestSHA
  `6ed1039545aa12ccc7b7369bf6d657661f5c2a89e003e161954a5a12e559df12`.
  plaque فارسی مرکز سپر را می‌پوشاند؛ فقط بخش بیرونی هنر اصلی محفوظ است. IDO همان
  source را کامپایل کرده؛ preview ترکیبی، تصویر emulator نیست. پایان‌بندی هنوز اصلی است.
- `native/persian_name_v1/` و `src/ootfa/player_name.py`: markerF0+8شناسهٔ7بیتی در
  همان8بایت ذخیره، نام‌های NTSC قدیمی بی‌تغییر. کیبورد/preview/فهرست ذخیره، Rتغییر
  صفحه، Cحرکت cursor و حذف/تأیید پیاده و host/IDO آزموده شده‌اند. آدرس‌های خروجی
  final2 شامل اصلاح caret است؛ extras.py ورودی‌های نهایی را با هش پین می‌کند.
  اتصال NAME به هر دو decoder/draw منتخب و اصلی اکنون پیاده و host/IDO آزموده است. SRAM/checksum اصلی
  تغییر نمی‌کند. آزمون واقعی ورود/ذخیره/کپی/بارگذاری/NAME هنوز انجام نشده است.
- `native/ocarina_v1/`: ممیزی16پیام086D..087C؛ safe header درcompact1 ازY146،
  جوهر16+سایه1 تاY163، پیش از clef166/نت169. stockhandler و draw/no-draw حفظ شود.
  CheckDecode0x10 فقط با metadata معتبر، بدونpendingRun و بایت بعدیEND مجاز است.

## اولین کارهای باقی

۱. fit `private/ootfa-v6-fit-20261101-a1-generated` تکمیل شد:2112پیام،55افزوده/0حذف؛
فقط0300/088BدارایBACKGROUND باقی‌اند؛ هر دو صفرقطعه/صفرنویسه دارند و متن حرفی برای ترجمه ندارند. اطلس245سلول/31360بایت است. نتیجه و log را بخوانید؛
این fit، ROM نیست. source پیام/کنترل/صفحه‌ها و تمام2057ID قبلی حفظ شوند. header
ساز داخل16px، و رقم‌ها از فونت stock با bounds واقعی reserve شوند.

۲. host checks و تست مستقل handlerهای عدد، pixel/ASan و NAME adapter کامل و passed شدند. تمام منابع
code ناقص باید پیش از build طولانی commit و snapshot شوند. clone جدید مستقل برای
v6 از pristine بسازید؛ هیچ درخت قبلی تغییر نکند.

۳. helper build را برای UI286، title object/overlay و file-select/NAME توسعه دهید؛
readback تمام byteهای نصب و حفظ بقیهٔDMA/relocation نیاز است. افزایش حجم فقط برای
دادهٔ لازم باشد؛ padding بزرگ قبلی بازنگردد.

۴. پس از host checks، fit نهایی را pin، generate/build/verify جدا، سپس title،
کیبورد فارسی/نام/ذخیره/بازکردن، عدد زنده، ساز و UI واقعی را در Rice4MB ببینید.
پچ/راهنما بعد از این شاهد ساخته شوند؛ آزمون Linux به Android/Windows تعمیم نیابد.

وضعیت اصلی در tasks/state/PROGRESS است. پس از هر مرحله، checkpoint/resume--check و
commit/push رویcodex/ootfa-progress؛ فایل‌های خصوصی و دارایی‌ها در Git نروند.


## وضعیت ساخت و باگ تازهٔ صورت زلدا

سورس یکپارچه و host checks پیش از build مستقل ذخیره می‌شوند. هدف تازه
`private/ootfa-v6-sample-20261102.z64` است؛ هنوز ساخته نشده. helper extras286بافت،
عنوان و نام را freeze می‌کند و تمام code/دوoverlay را با خروجیELF تطبیق می‌دهد؛
بقیهٔDMA همچنان باید برابر یا فقط دارای relocation اثبات‌شده باشند.

سه تصویر سیاه‌شدن صورت درprivate/user-feedback/zelda-face-20261102 حفظ شدند.
object_zl1 دراصل وv0.7 بایت‌یکسان و321relocation بازیگر En_Zl1 دقیق‌اند. گزارش مشابه
FZ/Glide64 در https://github.com/mupen64plus-ae/mupen64plus-ae/issues/907 وجود دارد.
علت نهایی/پروفایل کاربر و آزمون همان صحنه روی اصل هنوز باز است؛ هیچ اصلاح گرافیکی
بی‌تأیید واردROM نشده. بهبودهای اختیاری پروژه‌های دیگر پیش از ادغام، طبق درخواست
کاربر به تأیید مشخص نیاز دارند؛ خود رفع باگ گزارش‌شده مجاز است.
