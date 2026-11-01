# دستورکار ادامهٔ موتور بومی فارسی — E09 و E10 تا E15

آخرینکارE13است: FEEDBACK_V06_SCREENSHOTS_FA وnative/oot_v5مرجع‌اند. v5برایcursorchoice متادیتاازID/rawPageStart دارد،stockindex/handlerحفظمی‌شود؛compileropt-in وcompacticonOffset2درادغام.2تستnativepixel/sanitizer گذشته؛ROMv07هنوزساخته‌نشده. مبنایقبلیv06با1862پیام محفوظاست؛بندهایقدیمیپایین‌تاریخی‌اند.

> وضعیت جاری: E09 و G0 با نمونهٔ v0.5 پذیرفته شده‌اند؛ کار فعال E10 است. نمونهٔ ۱۳۱۹ پیام و ۳۴ منو و بستهٔ تست ساخته و با CRC، بازخوانی و مشاهدهٔ محدود تأیید شده‌اند. بدون تغییر یا شکست تازه، ساخت و آزمون‌های تکمیل‌شده تکرار نشوند. عبارت‌های «E09 باز» و «fixture ناتمام» در بندهای بعد تاریخی‌اند. [نتیجه و مسیر دقیق](../SAMPLE_20261030_BUILD_FA.md).

> ادامهٔ چت اصلی: fixture و آزمون پیکسل واقعی C/ASan/UBSan تکمیل و پاس شدند؛ [گزارش نمونه](../SAMPLE_20261030_BUILD_FA.md). R01 کامل و E09 فعال است. قبل از build طولانی source و checkpoint حفظ شود؛ سپس pipeline مرحله‌ای `native/oot_v3/build.py` از generate ادامه یابد. E09 داخل بازی هنوز پذیرفته نیست.

فرمان آزمون پیکسل واقعی (دارایی خصوصی آمریکا لازم است): `.venv/bin/python -m unittest discover -s native/oot_v3 -p 'test_runtime_pixels.py' -v`. آزمون‌های عمومی C بدون دارایی نیز با `cc -std=c99 -Wall -Wextra -Werror -pedantic native/oot_v3/test_runtime.c -o /tmp/ootfa-v3-runtime-check` و اجرای خروجی در دسترس‌اند. دستور ناموجودِ تاریخی پایین سند اکنون با این entrypoint جایگزین شده است.

> آخرین وضعیت ۳۰ اکتبر: [تحویل به چت اصلی](../HANDOFF_MAIN_CHAT_2026-10-30_FA.md). source R02 آماده و WIP سایه/guard ذخیره شده، ولی fixture C و آزمون‌ها هنوز تکمیل نیستند؛ قبل از generate آن را رفع کنید.

> به‌روزرسانی ۲۸ اکتبر: sourceهای تازه با provenance بازسازی ذخیره شده‌اند؛ شرح source غایب در بخش‌های قدیمی، خط مبنای تاریخی است. وضعیت و اقدام دقیق فعلی در [سند توقف](../PAUSE_2026-10-28_FA.md) است. هیچ ROM تازه یا پذیرش کامل E09/R03 وجود ندارد.

هدف: دیالوگ فارسی روی ROM اصلی N64، با حفظ منطق پیام، اتصال حروف، RTL و نمایش تدریجی منطقی.
این سند دستور اجراست؛ نتیجهٔ هیچ تست یا build آینده را پیشاپیش تأیید نمی‌کند.
مرجع وضعیت: [PROGRESS_FA](../PROGRESS_FA.md)، `PROJECT_STATE.json` و [برنامهٔ اجرا](../EXECUTION_PLAN_FA.md).
شناسه‌ها را در دفتر مرحلهٔ عمومی حفظ کنید؛ با تغییر وضعیت یا قرارداد، همین دستورکار نیز به‌روز شود.

## وضعیت واقعی در ۲۰۲۶-۱۰-۲۷

- v2 با ۱۰۸۹ پیام/۱۳۹۸ صفحه ساخته و همهٔ streamهای منتخب بازخوانی شده‌اند؛ فقط نمونه‌های محدودی داخل بازی دیده شده‌اند.
- NAME واقعی K، رنگ‌ها و چندصفحه در Linux/Rice/۴MB مشاهده شده؛ نام‌های بلند/مختلط و همهٔ حالت‌ها تأیید نشده‌اند.
- sourceهای `src/ootfa/stream_v3.py` و `native/oot_v3/{prepare.py,build.py,ootfa_v3_runtime.inc,supported-ids.json}` غایب‌اند.
- `.pyc` و گزارش خصوصی ۱۳۱۹پیامی v3 سرنخ‌اند؛ source قابل‌بازتولید یا ROM موفق v3 نیستند.
- درخت `private/v3-incomplete-before-ink-fix/oot-v3` شامل clone پایه است؛ log تولید خالی و `z_message.c` آن pristine است.
- E09 تا E15 پذیرفته نشده‌اند؛ مشاهدهٔ قدیمی v2 را به feature جدید تعمیم ندهید.
- L10 پیش‌نویس‌ها را تغییر داده؛ ROMهای قدیمی هنوز شامل آن اصلاح‌ها نیستند و L10 دوباره اعمال نمی‌شود.

## پیش‌نیاز و ترتیب

۱. ابتدا `AGENTS.md`، وضعیت تازه و بخش همین feature در برنامهٔ اجرا را بخوانید؛ `git status --short --branch` را ثبت کنید.
۲. R01 باید source و تست ماندگار را بازیابی یا با هویت/هش تازه بازسازی کند؛ گزارش، cache و حافظهٔ چت جای source نیستند.
۳. R02 باید پایهٔ پین‌شده و مسیر build ماندگار را معلوم کند؛ `/tmp` فعلاً مرجع قابل اتکا نیست.
۴. G0 یعنی source قابل‌بررسی/ساخت، پایهٔ معلوم و حفاظت خروجی‌های قبلی؛ قبل از آن build تازهٔ موتور آغاز نشود.
۵. ترتیب پذیرش: E09 → E10 → E11 → E12؛ E13 پس از E10، E14 پس از E11، E15 پس از E12 تا E14.
۶. هر feature را با یک مجموعهٔ کوچک ID پیاده کنید؛ سپس [B10](03_LAYOUT_MEMORY_FA.md) را تکرار کنید و دامنه را گسترش دهید.

## E09 — حریم واقعی جوهر؛ دروازهٔ build بعدی

۱. [ماتریس پذیرش جوهر](../NATIVE_V3_INK_ACCEPTANCE.md) را مبنای طراحی و regression قرار دهید.
۲. قرارداد pen origin، texture shift، bbox، advance، reserve و shrink را بین compiler/runtime صریح بنویسید.
۳. `j` وزیرمتن advance=۳ و shift=۱ دارد؛ bbox=`[0,2,3,14]` یعنی جوهر می‌تواند یک پیکسل چپ قلم باشد.
۴. NAME از فونت stock استفاده می‌کند: `f` advance=۶/ink_right=۸ و `T` advance=۹/ink_right=۱۰؛ سنجهٔ وزیرمتن جانشین نیست.
۵. bbox واقعی هر رشته، شامل ink_left/right، جدا از مجموع advance سنجیده شود؛ proof سراسری ۱۲۰پیکسل کافی نیست.
۶. NAMEهای `f,T,Wf,WT,fffffffT,WWWWWWWW,K,A B` و فاصلهٔ پایانی؛ `j` دو سوی NAME و آیکون؛ دو NAME هم‌خط را بررسی کنید.
۷. تبدیل shrink از مختصات اصلی دقیقاً یک‌بار اعمال شود؛ crop، clamp خاموش و صرفاً افزایش reserve راه‌حل نیست.
۸. static T با origin=۲۳۲ و bbox right=۸ در عرض۲۴۰ مجاز؛ origin=۲۳۳ باید رد یا بازچینی شود.
۹. oracle تست Python/C از پیکسل واقعی I4 باشد؛ bounds جوهر در compiler و runtime هر دو کنترل شوند.
پذیرش: تست مستقل و سورس‌دار، fit تازه، سپس ROM مستقل و مشاهدهٔ مرزها در Linux/Rice/۴MB؛ تا آن زمان E09 باز است.

## E10 — SHIFT

۱. نمونهٔ `0x000F` و پیام‌های مقدمه را با کاتالوگ فعلی تطبیق دهید؛ bytes و ترتیب کنترل اصلی را نگه دارید.
۲. سیاست اثر SHIFT روی مختصات فارسی را مستند کنید؛ حذف refusal به‌تنهایی پیاده‌سازی نیست.
۳. چند SHIFT، چندخط، COLOR و آرگومان شبیه opcode را در تست ترکیبی بگنجانید؛ operand اتمیک بماند.
۴. sourceهای بازی پین‌شده را فقط با generator قابل‌بررسی تغییر دهید؛ مسیرهای unselected/credits اصلی بمانند.
پذیرش: host checks، fit و ROM جدا؛ مقدمه و نمونهٔ SHIFT واقعاً دیده شوند. ۲۴۱ نامزد تک‌مانعی وعدهٔ افزایش پوشش نیست.

## E11 — آیکون دکمه

۱. icon را یک واحد اتمیک bidi با ابعاد/عرض واقعی تعریف کنید؛ متن منطقی دو سوی آن را حفظ کنید.
۲. decoder و draw باید دقیقاً cache یکسان مصرف کنند؛ custom glyph مصرف stock texture ندارد، stock icon ممکن است داشته باشد.
۳. هر خانوادهٔ A/B/C/Z/R/L و جهت‌ها را از تعریف اصلی بشناسید؛ operand، رنگ و reveal را آزمایش کنید.
۴. NAME و `j` کنار icon، چند icon هم‌خط، quicktext و cache نزدیک حد را بررسی کنید.
پذیرش: راهنمای کنترلر واقعی در بازی، بدون برخورد، جابه‌جایی glyph یا مصرف ناهماهنگ cache؛ fit تازه.

## E12 — تصویر ITEM_ICON

۱. از handler اصلی آیتم و قالب تصویر/palette استفاده کنید؛ برای هنر اصلی فضای جدا از متن رزرو شود.
۲. ID نمونه را با catalog/actor تطبیق دهید؛ `0x0004` فقط مثال تاریخی خصوصی است، مسیر دستیابی نیز ثبت شود.
۳. تصویرهای دارای ابعاد/حالت متفاوت و ترکیب icon دکمه/NAME بررسی شوند؛ مستطیل رزرو و جوهر متن برخورد نکنند.
۴. رویداد دریافت آیتم، صدا، سرعت متن و خروج popup با پایه مقایسه شود.
پذیرش: دریافت واقعی آیتم و تصویر آن، شواهد frame/ROM، readback و bounds سالم؛ preview میزبان کافی نیست.

## E13 — TWO_CHOICE سپس THREE_CHOICE

۱. ابتدا دوگزینه‌ای را مستقل کامل کنید؛ ID و شرط actor با catalog معلوم شود؛ سپس سراغ سه‌گزینه‌ای بروید.
۲. مکان ردیف‌های متن و cursor را از یک قرارداد چیدمان بسازید؛ فارسی‌کردن متن جایگزین cursor mapping نیست.
۳. هر گزینه، بازگشت/لغو، انتخاب پیش‌فرض و ورود دوباره به گفتگو را با ورودی واقعی امتحان کنید.
۴. نتیجهٔ branch و event را با پایه مقایسه کنید؛ رنگ highlight و reveal متن نیز ثبت شوند.
پذیرش: همهٔ گزینه‌ها به نتیجهٔ درست برسند؛ یک screenshot از فهرست، آزمون انتخاب نیست.

## E14 — نام، عدد، زمان و امتیاز پویا

۱. NAMEهای کوتاه/هشت‌حرفی/مختلط و چند درج هم‌خط را با معیار E09 تثبیت کنید؛ نام ذخیره با «لینک» جایگزین نشود.
۲. TIME، TOKENS، POINTS، RACE_TIME، HIGHSCORE، FISH_INFO و MARATHON_TIME هرکدام زیرمرحلهٔ جدا داشته باشند.
۳. مقدار از handler واقعی بازی بیاید؛ عدد/لاتین درون جمله LTR و واحد پویا اتمیک باشد؛ عرض پس از درج واقعی سنجیده شود.
۴. حداقل/حداکثر، صفر، فاصله، چند درج و گذار تعداد رقم را آزمایش کنید؛ کنترل‌ها و stock cache هم‌تراز بمانند.
پذیرش: نمونهٔ واقعی تایمر/فروشگاه/امتیاز مرتبط با همان handler؛ پشتیبانی NAME اثبات پشتیبانی بقیه نیست.

## E15 — حالت‌های ویژه و رفتار پیام

۱. OCARINA و BACKGROUND را بر اساس state machine اصلی جداگانه گسترش دهید؛ حالت ساز و زمینه فقط متن ثابت نیستند.
۲. TEXTID، EVENT، SFX، fade، سرعت، quicktext، UNSKIPPABLE و ادامه/لغو را در سناریوهای مرتبط بررسی کنید.
۳. operandهایی مانند `02/03/09` باید اتمیک بمانند؛ scanner نباید آن‌ها را پایان یا دستور مستقل فرض کند.
۴. هر خانواده با ورودی، مسیر رسیدن و رفتار موردانتظار پایه سند داشته باشد؛ ویژگیِ فاقد سناریو رد صریح شود.
پذیرش G1: مجموعهٔ نمایندهٔ همهٔ ویژگی‌ها واقعاً در بازی مشاهده شود؛ بوت/کامپایل به‌تنهایی کافی نیست.

## فرمان‌های موجود برای اعتبارسنجی

از `/workspace/zelda` اجرا کنید؛ این‌ها تست v2 موجودند و passing آن‌ها E09/v3 را خودکار نمی‌بندد.

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m unittest discover -s native/oot_v2 -p 'test_*.py' -v
cc -std=c99 -Wall -Wextra -Werror -pedantic native/ootfa_renderer.c native/test_renderer.c -o /tmp/ootfa-core-check
/tmp/ootfa-core-check
cc -std=c99 -Wall -Wextra -Werror -pedantic native/oot_v2/test_runtime.c -o /tmp/ootfa-runtime-check
/tmp/ootfa-runtime-check
cc -std=c99 -Wall -Wextra -Werror -pedantic -fsanitize=address,undefined native/oot_v2/test_runtime.c -o /tmp/ootfa-runtime-sanitized
/tmp/ootfa-runtime-sanitized
```

نام فرمان تست v3 هنوز ارائه نمی‌شود؛ پس از R01 آن را از entrypoint واقعی افزوده و در همین سند ثبت کنید.
تست skipped به‌علت نبود pristine با pass متفاوت است؛ crash یا شکست sanitizer نیز با علت دقیق ثبت شود.
برای اجرای ROM تازه فقط پس از دروازه‌ها، از harness موجود و پوشهٔ تازه استفاده و تصویر را واقعاً بازبینی کنید.
راهنمای فرمان/ورودی‌های آزموده‌شده در [PROGRESS_FA](../PROGRESS_FA.md) و [emulator-validation](../emulator-validation.md) است؛ سناریوهای جدید زمان‌بندی تازه می‌خواهند.

## تحویل، checkpoint و ادامه

- برای هر E: commit ورودی، هش compiler/runtime/font/draft، IDها، policy، دستور و exit code، passed/failed/skipped/unrun ذخیره شود.
- source/test پیش از build طولانی commit شوند؛ generated game code، ROM، capture، save و catalog در `private/` بمانند.
- هر ROM جدید به build/readback/CRC/BPS و screenshot دارای frame/هش خودش پیوند بخورد؛ خروجی قدیمی بازنویسی نشود.
- کارت E مربوط در `tasks.json`، `next_action` و در صورت نیاز `active_task` باید «تسک، زیرقدم، ورودی، خروجی و مانع دقیق» را بیان کنند؛ PROGRESS و همین دستورکار هم‌زمان اصلاح شوند.
- سپس `.venv/bin/python scripts/checkpoint.py` اجرا و diff بازبینی شود؛ این ابزار next_step را از کارت فعال منتقل می‌کند ولی خودش Eها را قبول نمی‌کند. `python3 scripts/resume.py --check` پس از ذخیره الزامی است.
- در نقطهٔ توقف، آنچه اجرا نشده صریح بماند؛ ذخیرهٔ محلی خصوصی با push عمومی کد یکسان نیست.
- پس از commit/push مجاز، bundle و SHA تأییدشدهٔ سرور طبق دستورکار عمومی ثبت شوند؛ به سابقهٔ چت تکیه نکنید.
