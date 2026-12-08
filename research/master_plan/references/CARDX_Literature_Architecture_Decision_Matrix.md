# CARD-X — دفتر تصمیم معماری و ممیزی منابع (پیشنهاد 0.1)
تاریخ: ۸ دسامبر ۲۰۲۶
**دامنه:** بازخوانی فصل اول نسخه ۱٫۰ و تطبیق با فهرست BibTeX پیشین. این دفتر نقد انتقال‌پذیری است، نه گزارش مطالعه مجدد متن کامل همه مقالات یا SLR رسمی. ۱۲۴ ارجاع شماره‌دار فصل، به‌علاوه شش مدخل بانک قبلی که عنوانشان در فهرست Word یافت نشد (۱۲۹ قبلی + مقاله جدید [64] = ۱۳۰ رکورد نامزد، نه لزوماً ۱۳۰ مطالعه یکتا).
**سطح شواهد:** برای هر ردیف، اصل منبع از فهرست فصل استخراج شده است. ستون بازبینی بیرونی فقط برای منابع منتخب لینک بررسی‌شده در این نوبت دارد؛ سطح آن از صفحه ناشر/چکیده تا متن اصلی منتخب متفاوت است. سایر ردیف‌ها بر فصل و دانش روش‌شناختی تکیه دارند و نیازمند ممیزی متن اصلی‌اند. تصمیم‌ها پیشنهادی‌اند، نه نتایج تجربی.
## ماتریس ۱۲۴ ارجاع فصل اول

| شماره | تصمیم | برداشت برای CARD-X | نقد / شرط استفاده | بازبینی بیرونی در این نوبت |
|---:|---|---|---|---|
| 1 | زمینه | ابعاد ناوبری اجتماعی و بنچمارک | مرور است؛ شاهد برتری یک الگوریتم انتخاب پاداش نیست. | فصل؛ متن اصلی بازبینی نشده |
| 2 | مرجع | ترجیحات عبور اجتماعی | وابستگی به فرهنگ و سناریو؛ قاعده عبور ثابت را تحمیل نکنیم. | فصل؛ متن اصلی بازبینی نشده |
| 3 | هسته | CrowdNav و مدل تعامل | Attention را وارد مقایسه اولیه نکنیم؛ تغییر سیاست با تغییر پاداش مخدوش می‌شود. | فصل؛ متن اصلی بازبینی نشده |
| 4 | مبانی | MDP، Bellman و off-policy | مبانی است نه شواهد صرفه‌جویی در پروژه. | فصل؛ متن اصلی بازبینی نشده |
| 5 | هسته | SAC و استفاده از replay | نسخه اصلی با SB3 فعلی متفاوت است؛ نسخه و defaults قفل شوند. | فصل؛ متن اصلی بازبینی نشده |
| 6 | مرجع | دو Critic و TD3 | تغییر learner در آزمایش اصلی اثر پاداش را مخدوش می‌کند. | فصل؛ متن اصلی بازبینی نشده |
| 7 | مرجع | کنترل پیوسته mapless | تعمیم sim-to-real مقاله به H10 خودکار نیست. | فصل؛ متن اصلی بازبینی نشده |
| 8 | مرجع | Native و ناوبری جمعیت | RNN/PPO را با SAC ساده مخلوط نکنیم؛ قرارداد پاداش مستقل ثبت شود. | فصل؛ متن اصلی بازبینی نشده |
| 9 | کنترل | پایش اختلاف بازده و هدف واقعی | بهبود بازده ممکن است هدف را بدتر کند؛ پاداش را معیار رتبه نکنیم. | فصل؛ متن اصلی بازبینی نشده |
| 10 | کنترل | مثال نقض reward hacking | آزمون محدود گواه نبود سوءاستفاده نیست. | فصل؛ متن اصلی بازبینی نشده |
| 11 | کنترل | تعمیم هدف در تغییر توزیع | پنل سناریو و خانواده پاداش جدا؛ شکست هدف را از شکست قابلیت جدا کنیم. | فصل؛ متن اصلی بازبینی نشده |
| 12 | زمینه | وابستگی معنای پاداش به محیط | استنباط بیزی هدف برای مسئله با هدف هندسی معلوم سربار اضافی دارد. | فصل؛ متن اصلی بازبینی نشده |
| 13 | کنترل | طبقه‌بندی خطرهای RL | چک‌لیست خطر است نه گواه ایمنی. | فصل؛ متن اصلی بازبینی نشده |
| 14 | زمینه | شکل‌دهی دستی در ناوبری | مرور و متن محدود؛ اعداد قابل انتقال مستقیم نیستند. | فصل؛ متن اصلی بازبینی نشده |
| 15 | کنترل | بیش‌برازش در طراحی آزمون‌وخطا | ارزیاب و held-out را از حلقه LLM جدا کنیم. | فصل؛ متن اصلی بازبینی نشده |
| 16 | زمینه | سنتز برنامه پاداش و هزینه | مرور ثانویه؛ ادعای تازگی را از مقاله اولیه بسنجیم. | [منبع](https://www.mdpi.com/2078-2489/17/9/925) |
| 17 | زمینه | رابط Generative AI و RL | نقش LLM را به طراحی محدود کنیم؛ مقایسه حوزه‌ها ناهمگن است. | فصل؛ متن اصلی بازبینی نشده |
| 18 | اقتباس | نمایش پارامتری هدف | MPC به جای RL است؛ الگوریتم را مستقیماً منتقل نکنیم. | فصل؛ متن اصلی بازبینی نشده |
| 19 | هسته | انتزاع فشرده محیط و تولید کد | درستی کد کافی نیست؛ قرارداد مشاهده دقیق و آزمون مستقل لازم است. | فصل؛ متن اصلی بازبینی نشده |
| 20 | هسته | بازتاب آماری مؤلفه‌ها | آموزش کامل جمعیت و سخت‌افزار موازی گران است؛ baseline اقتباسی. | فصل؛ متن اصلی بازبینی نشده |
| 21 | اقتباس | بازخورد مسیر و روند، TPE تشخیصی | ترجیح مسیر ثابت پیش‌بینی عملکرد SAC نیست؛ حذف آماری بدون کالیبراسیون ممنوع. | [منبع](https://www.sciencedirect.com/science/article/pii/S0950705125011104) |
| 22 | هسته | تخصیص بلوکی آنلاین و حفظ یادگیرنده | regret مقاله با انتخاب ایمن نهایی فرق دارد؛ رقیب مستقیم scheduler. | [منبع](https://arxiv.org/html/2410.13837) |
| 23 | هسته | افزایش تدریجی هزینه و بازخورد | A2C→PPO و شباهت توزیع تضمین رتبه نیست؛ پیش‌چاپ و baseline نزدیک. | [منبع](https://arxiv.org/html/2605.11859v1) |
| 24 | اقتباس | جدا کردن ساختار و وزن | خودسازگاری LLM عدم قطعیت ایمنی نیست؛ BO هزینه RL دارد. | [منبع](https://arxiv.org/abs/2507.02256) |
| 25 | هسته | بانک مشترک، relabel، انتخاب تعامل و انتقال | چند سیاست موازی سربار محاسباتی دارد؛ انتقال Critic و مقیاس ریسک دارد؛ رقیب اصلی. | [منبع](https://proceedings.neurips.cc/paper_files/paper/2025/hash/21b5d3a17aa5525f30bfd2bc59ac3a48-Abstract-Conference.html) |
| 26 | مبانی | رده‌بندی safe RL | مرور است؛ قید ارزیابی معادل محافظ نیست. | فصل؛ متن اصلی بازبینی نشده |
| 27 | اختیاری | CPO به‌عنوان مرجع مقید | learner متفاوت و قیود امید ریاضی؛ برای MVP استفاده نشود. | فصل؛ متن اصلی بازبینی نشده |
| 28 | اختیاری | تفکیک هزینه قید و پاداش | ضریب جریمه پویا به خودی خود نرخ برخورد را تضمین نمی‌کند. | فصل؛ متن اصلی بازبینی نشده |
| 29 | کنترل | هزینه مستقل و بنچمارک ایمنی | وظیفه متفاوت؛ مقیاس Safety Gym به H10 منتقل نشود. | فصل؛ متن اصلی بازبینی نشده |
| 30 | کنترل | استانداردسازی هزینه ایمنی | بنچمارک جایگزین محیط مسئله نیست. | فصل؛ متن اصلی بازبینی نشده |
| 31 | مبانی | تفاوت قیود اپیزودی، مورد انتظار و ریسک | قید مورد انتظار تنزیلی با احتمال اپیزود برخورد متفاوت است. | فصل؛ متن اصلی بازبینی نشده |
| 32 | روش‌شناسی | snowballing و ثبت منشأ | پروتکل اجرا نشده را تکمیل‌شده ننامیم. | فصل؛ متن اصلی بازبینی نشده |
| 33 | روش‌شناسی | غربالگری و کیفیت شواهد | برای انواع مطالعات نمره واحد ناموجه است. | فصل؛ متن اصلی بازبینی نشده |
| 34 | روش‌شناسی | PRISMA و جریان واقعی مطالعات | بدون شمار واقعی نمودار مرور رسمی نداریم. | فصل؛ متن اصلی بازبینی نشده |
| 35 | مرجع | PPO کنترل الگوریتمی آینده | on-policy با reuse SAC یکسان نیست؛ فعلاً ثابت نگه داریم. | فصل؛ متن اصلی بازبینی نشده |
| 36 | اقتباس | شکل‌دهی پتانسیلی با gamma و پایان صحیح | حفظ سیاست بهینه مشروط است؛ تضمین سرعت یا ایمنی نیست. | فصل؛ متن اصلی بازبینی نشده |
| 37 | کنترل | کلاس‌های هم‌ارزی | تشابه پاداش با یادگیری محدود یکسان نیست. | فصل؛ متن اصلی بازبینی نشده |
| 38 | اقتباس | سرعت یادگیری و شکاف عمل | سیاست هدف و فروض مسئله لازم؛ proxy مستقیم SAC نیست. | فصل؛ متن اصلی بازبینی نشده |
| 39 | اقتباس | پاداش طبقه‌ای و ترتیب هدف | قیود نظری وظیفه جذب‌کننده؛ توقف محافظه‌کارانه را موفقیت ننامیم. | فصل؛ متن اصلی بازبینی نشده |
| 40 | مرجع | dense shaping برای ناوبری | دسترسی محدود؛ ضرایب را بدون آزمایش کپی نکنیم. | فصل؛ متن اصلی بازبینی نشده |
| 41 | کنترل | ارزیابی چندبعدی اجتماعی | راهنما؛ شاخص فاصله جانشین آسایش است نه ترجیح واقعی انسان. | فصل؛ متن اصلی بازبینی نشده |
| 42 | مرجع | سناریوهای مشترک و benchmark | بازپخش انسان غیرواکنشی؛ داده برای آزمون تعامل کافی نیست. | فصل؛ متن اصلی بازبینی نشده |
| 43 | اقتباس | جریمه نرم فاصله با دامنه و پهنا | اثر پارامترها به توزیع و مقیاس وابسته است. | فصل؛ متن اصلی بازبینی نشده |
| 44 | اختیاری | مدل رفتار انسان در HuNavSim | ROS2 و هزینه اضافی؛ تعمیم پس از H10. | فصل؛ متن اصلی بازبینی نشده |
| 45 | کنترل | تغییر مدل عابر مستقل از تراکم | حساسیت محیط مطالعه دیگر؛ اعداد به H10 تعمیم داده نشوند. | فصل؛ متن اصلی بازبینی نشده |
| 46 | زمینه | طبقه‌بندی LLM در RL | مرور عمومی؛ نه شاهد برتری روش تولید پاداش. | فصل؛ متن اصلی بازبینی نشده |
| 47 | زمینه | تفکیک نقش LLM و VLM | گسترش نقش مدل ممکن است هزینه را افزایش دهد. | فصل؛ متن اصلی بازبینی نشده |
| 48 | زمینه | تفکیک امتیاز، ترجیح، تکمیل و پیشرفت | پیش‌چاپ؛ توان داوری رفتار پیش‌بینی یادگیری نیست. | فصل؛ متن اصلی بازبینی نشده |
| 49 | رد از هسته | امتیاز مستقیم از LLM | فراخوانی در حلقه تعامل گران؛ محیط‌های بازی متفاوت. | فصل؛ متن اصلی بازبینی نشده |
| 50 | اقتباس | بازخورد موفقیت برای اصلاح | آستانه ثابت و PPO؛ اصلاح اجباری ممکن است بی‌فایده باشد. | فصل؛ متن اصلی بازبینی نشده |
| 51 | اختیاری | تولید هدف و پاداش و کنترل API | هدف‌شرطی و چندوظیفه‌ای؛ نیاز فعلی نداریم. | فصل؛ متن اصلی بازبینی نشده |
| 52 | اختیاری | دانش ایمنی و تصادفی‌سازی دامنه | مداخله همزمان در محیط اثر پاداش را مخدوش می‌کند. | فصل؛ متن اصلی بازبینی نشده |
| 53 | اقتباس | نقد کد و تحلیل مسیر | نقش‌های چند LLM و imitation گران؛ استخراج رویداد عددی کافی برای MVP. | فصل؛ متن اصلی بازبینی نشده |
| 54 | اقتباس | جداسازی ساختار از وزن | رتبه ترجیحی نیاز به داور و پوشش دارد؛ بهبود کیفیت تضمین نمی‌شود. | فصل؛ متن اصلی بازبینی نشده |
| 55 | اختیاری | نگهداری تاریخچه و والدهای پاداش | جمعیت تکاملی بزرگ و feedback انسانی هزینه دارند. | فصل؛ متن اصلی بازبینی نشده |
| 56 | اقتباس | ماژول و تغییر وزن | متن پیشین محدود؛ رأی داور و crossover را وارد MVP نکنیم. | [منبع](https://proceedings.mlr.press/v267/li25v.html) |
| 57 | اختیاری | درخت نسب پاداش و تاریخچه | MCTS جست‌وجوی بزرگ و آموزش‌های اضافی؛ lineage ساده کافی است. | فصل؛ متن اصلی بازبینی نشده |
| 58 | تعلیق | دانش پیشین هدایت یادگیری | جزئیات متن محدود؛ الگوریتم بازسازی نشده. | فصل؛ متن اصلی بازبینی نشده |
| 59 | تعلیق | انتخاب مدل/دما با بازخورد | جزئیات ناکافی؛ بهینه‌سازی فراخوانی اولویت دوم است. | فصل؛ متن اصلی بازبینی نشده |
| 60 | هسته | مخزن مؤلفه، reflection، rollback | پیش‌چاپ؛ credit ترکیبی همبستگی علّی نیست. | [منبع](https://arxiv.org/html/2608.18827v1) |
| 61 | اقتباس | شناسه و ثبت ویژگی واحدهای پاداش | امتیاز مؤلفه وابسته به ترکیب؛ پایگاه دانش بزرگ فعلاً لازم نیست. | [منبع](https://www.techscience.com/cmc/v89n1/68464/html) |
| 62 | اقتباس | پیشرفت پتانسیلی و زیرهدف | زیرهدف ممکن است توقف ایمن را جریمه کند؛ حالت افزوده باید ثبت شود. | فصل؛ متن اصلی بازبینی نشده |
| 63 | اقتباس | بازخورد شکست با شواهد | VLM هزینه دارد و مشاهده علت را اثبات نمی‌کند؛ جایگزین عددی آزموده شود. | فصل؛ متن اصلی بازبینی نشده |
| 64 | کنترل | کنترل هم‌پرامپت و هم‌بودجه، اصلاح انتخابی | پیش‌چاپ؛ اصلاح مکرر مزیت عمومی ندارد؛ تشخیص شکست می‌تواند مثبت کاذب باشد. | [منبع](https://arxiv.org/html/2605.28918v2) |
| 65 | اختیاری | ترجیح زوج مسیر و انتخاب فعال | هدف هندسی معلوم است؛ هزینه ناظر و مدل پاداش اضافه فعلاً توجیه ندارد. | فصل؛ متن اصلی بازبینی نشده |
| 66 | اقتباس | ارزش اطلاعات برای انتخاب شاهد | مدل خطی ترجیح با سیاست در حال آموزش متفاوت است. | فصل؛ متن اصلی بازبینی نشده |
| 67 | اختیاری | دموی خبره و ترجیح | هزینه تولید نمایش باید محاسبه شود؛ فرض وجود خبره ناموجه است. | فصل؛ متن اصلی بازبینی نشده |
| 68 | اختیاری | رتبه نمایش غیر بهینه | رتبه مسیر با رتبه قابلیت یادگیری پاداش متفاوت است. | فصل؛ متن اصلی بازبینی نشده |
| 69 | رد از هسته | تعریف هدف از embedding | هندسه عددی موجود؛ استنتاج چندوجهی اطلاعات افزوده اثبات نشده. | فصل؛ متن اصلی بازبینی نشده |
| 70 | اقتباس | cache و محدود کردن اهداف تکراری | اکتشاف پیش‌آموزشی با انتخاب پاداش متفاوت است. | فصل؛ متن اصلی بازبینی نشده |
| 71 | رد از هسته | پاداش ویدئویی انتهای اپیزود | نیاز به encoder و PPO؛ هزینه و اطلاعات زائد برای H10 عددی. | فصل؛ متن اصلی بازبینی نشده |
| 72 | اختیاری | تفاضل ارزش ضمنی پیشرفت | نمایش زبانی-بصری و داده پیش‌آموزش لازم است. | فصل؛ متن اصلی بازبینی نشده |
| 73 | رد از هسته | CLIP به عنوان پاداش مستقیم | شباهت تصویر لزوماً خطر هندسی یا هدف را نمایش نمی‌دهد. | فصل؛ متن اصلی بازبینی نشده |
| 74 | اختیاری | یادگیری مدل محلی از مقایسه رویداد | آموزش مدل پاداش اضافه؛ داده عددی فعلی کافی‌تر است تا خلافش ثابت شود. | فصل؛ متن اصلی بازبینی نشده |
| 75 | اقتباس | جداسازی پرسش VLM از RL و relabel | مدل پاداش و ترجیح تصویر اضافه؛ relabel کد مستقیم ساده‌تر است. | فصل؛ متن اصلی بازبینی نشده |
| 76 | اقتباس | کد محلی به جای استنتاج در هر گام | تشخیص بصری نیاز نیست؛ آزمون کد و نمونه منفی مفید است. | فصل؛ متن اصلی بازبینی نشده |
| 77 | رد از هسته | نمونه شکست و ضدواقع دستور | مدل چندمیلیاردی برای لپ‌تاپ مناسب نیست؛ پیش‌چاپ. | فصل؛ متن اصلی بازبینی نشده |
| 78 | رد از هسته | تفکیک پیشرفت و تکمیل و نرخ فراخوانی | مدل بزرگ و سربار inference؛ پیش‌چاپ. | فصل؛ متن اصلی بازبینی نشده |
| 79 | اختیاری | بازخورد اجتماعی رویدادمحور | هزینه planner و مداخله با پاداش RL قابل قیاس مستقیم نیست. | فصل؛ متن اصلی بازبینی نشده |
| 80 | اقتباس | اصلاح و توقف پس از صلاحیت | تعریف موفقیت رانندگی بقاست نه رسیدن به هدف؛ هزینه تمام نامزدها نامعلوم. | فصل؛ متن اصلی بازبینی نشده |
| 81 | اختیاری | نمونه منفی و پاداش عمل‌محور آفلاین | پوشش نمایش و ترجیح؛ عمل بدیل تصویر پیامد واکنشی را نشان نمی‌دهد. | فصل؛ متن اصلی بازبینی نشده |
| 82 | رد از هسته | یادگیری معکوس از خبره | دینامیک پرنده و هزینه نمایش؛ هدف مسئله ما صریح است. | فصل؛ متن اصلی بازبینی نشده |
| 83 | اقتباس | ساخت تدریجی مؤلفه‌های پاداش | تغییر مشاهده/نقطه مسیر اثر مستقل پاداش را مخدوش می‌کند. | فصل؛ متن اصلی بازبینی نشده |
| 84 | تشخیصی | EPIC برای تشابه و تنوع | فاصله از مرجع کیفیت آموزش محدود SAC نیست. | فصل؛ متن اصلی بازبینی نشده |
| 85 | اختیاری | بهینه‌سازی دولایه پاداش | فرادگرادیان و هدف مرجع؛ سربار در مقایسه با راه ساده. | فصل؛ متن اصلی بازبینی نشده |
| 86 | تشخیصی | DARD حساس به دینامیک | بدون T واکنشی معتبر استفاده برای حذف ممنوع. | فصل؛ متن اصلی بازبینی نشده |
| 87 | تشخیصی | STARC و کران regret تحت فروض | تقریب در فضای پیوسته و محدودیت آموزش؛ تشابه نه پیش‌بینی مطلق. | فصل؛ متن اصلی بازبینی نشده |
| 88 | اقتباس | pause/resume و freeze-thaw | مدل منحنی نیازمند داده؛ checkpoint ادامه دقیق را مستقیم استفاده کنیم. | فصل؛ متن اصلی بازبینی نشده |
| 89 | مرجع | Successive Halving | حذف زودهنگام ممکن است late bloomer را از بین ببرد. | فصل؛ متن اصلی بازبینی نشده |
| 90 | اختیاری | انتقال جمعیتی و تغییر تنظیمات | تغییر reward و hyperparameter همزمان اثر علمی را مبهم می‌کند. | فصل؛ متن اصلی بازبینی نشده |
| 91 | مبانی | fidelity و حساب هزینه | مرور است؛ وجود سطح ارزان معتبر باید آزموده شود. | فصل؛ متن اصلی بازبینی نشده |
| 92 | اقتباس | بازبرچسب هدف در HER | هدف عوض‌شده با پاداش دلخواه یکسان نیست؛ terminal باید سازگار باشد. | فصل؛ متن اصلی بازبینی نشده |
| 93 | مبانی | OPE و شرط پوشش | ارزش سیاست ثابت، نه سیاست آینده؛ log-prob و پوشش لازم. | فصل؛ متن اصلی بازبینی نشده |
| 94 | اختیاری | Successor Features/GPI | خطی بودن ویژگی و پوشش سیاست‌ها؛ مسیر جایگزین نه MVP. | فصل؛ متن اصلی بازبینی نشده |
| 95 | اختیاری | CQL برای کاهش extrapolation | به‌روزرسانی و سربار اضافه؛ فقط اگر SAC با داده مشترک شکست بخورد. | فصل؛ متن اصلی بازبینی نشده |
| 96 | اقتباس | اختلاط داده قدیم/تازه | RLPD کامل شامل انتخاب‌های critic و UTD است؛ مخلوط ساده را RLPD کامل ننامیم. | [منبع](https://proceedings.mlr.press/v202/ball23a.html) |
| 97 | هسته | بازبرچسب سازگار کل تجربه پس از تغییر پاداش | PEBBLE یادگیری ترجیح است؛ هدف و پایش مستقل را حفظ کنیم. | [منبع](https://proceedings.mlr.press/v139/lee21i.html) |
| 98 | اختیاری | UVFA و conditioning بر هدف/پاداش | تداخل گرادیان و تعمیم خارج از وزن‌های دیده‌شده؛ رقیب تک‌سیاستی آینده. | فصل؛ متن اصلی بازبینی نشده |
| 99 | مبانی | محدودیت offline RL | بدون پوشش، پیش‌آموزش می‌تواند انتقال منفی داشته باشد. | فصل؛ متن اصلی بازبینی نشده |
| 100 | کنترل | استاندارد داده و تنوع کیفیت | D4RL بنچمارک ناوبری ما نیست؛ قرارداد provenance اقتباس شود. | فصل؛ متن اصلی بازبینی نشده |
| 101 | اختیاری | IQL از داده ثابت | learner تازه و مقایسه جدا؛ ممکن است هزینه گرادیان بالا رود. | فصل؛ متن اصلی بازبینی نشده |
| 102 | تعلیق | Doubly Robust OPE | پوشش و مدل رفتار/ارزش کافی در recorder فعلی تأیید نشده. | فصل؛ متن اصلی بازبینی نشده |
| 103 | کنترل | طرح آزمایش و واحد مستقل | اپیزود و seed و جست‌وجو واحدهای متفاوت‌اند. | فصل؛ متن اصلی بازبینی نشده |
| 104 | کنترل | تحلیل توان | تعداد seed با واریانس واقعی تعیین شود نه عرف ثابت. | فصل؛ متن اصلی بازبینی نشده |
| 105 | کنترل | حساسیت نتایج RL به پیاده‌سازی و seed | نسخه و hyperparameter مشترک ثبت شود. | فصل؛ متن اصلی بازبینی نشده |
| 106 | کنترل | IQM، bootstrap و عدم قطعیت | نباید شکست ایمنی پشت میانگین پنهان شود؛ نمونه کوچک محدود است. | فصل؛ متن اصلی بازبینی نشده |
| 107 | تعلیق | Double RL برای OPE | اعتبار مدل کمکی و پوشش لازم؛ عملکرد آینده پاداش را تخمین نمی‌زند. | فصل؛ متن اصلی بازبینی نشده |
| 108 | هسته | مفهوم bias سطح ارزان | کران اختلاف checkpoint تا افق نهایی معلوم نیست؛ تضمین را منتقل نکنیم. | [منبع](https://papers.neurips.cc/paper_files/paper/2022/hash/71c31ebf577ffdad5f4a74156daad518-Abstract-Conference.html) |
| 109 | هسته | تخصیص بر اساس هزینه و اطلاعات fidelity | تخمین bias و فرض‌های بازو باید اعتبارسنجی شود. | [منبع](https://papers.neurips.cc/paper_files/paper/2024/hash/dc9e095f668044e7a0909a4ea3926beb-Abstract-Conference.html) |
| 110 | اختیاری | دانش مثبت/منفی معنایی رانندگی | مشاهدات و تعریف بقا متفاوت؛ VLM فعلاً زائد است. | فصل؛ متن اصلی بازبینی نشده |
| 111 | اختیاری | پاداش معنایی و cache | برخورد کم ممکن است ناشی از عدم حرکت باشد. | فصل؛ متن اصلی بازبینی نشده |
| 112 | اقتباس | پرسش فعال و کنترل توقف | ترجیح رانندگی هدف متفاوت؛ صرف جریمه برخورد کافی نیست. | فصل؛ متن اصلی بازبینی نشده |
| 113 | اختیاری | محافظ پیش‌بین و هدایت سیاست | مداخله در عمل اثر reward-only را تغییر می‌دهد؛ خارج از MVP. | فصل؛ متن اصلی بازبینی نشده |
| 114 | هسته | تفکیک معیار عملکرد و قید ایمنی در BAI | بازوهای ثابت و ایمنی هنگام اکتشاف با checkpointهای متغیر متفاوت‌اند. | [منبع](https://proceedings.mlr.press/v151/wang22h.html) |
| 115 | مرجع | Hyperband برای بودجه‌های متفاوت | هزینه چند bracket ممکن است برای لپ‌تاپ زیاد باشد. | فصل؛ متن اصلی بازبینی نشده |
| 116 | اختیاری | BOHB و جست‌وجوی وزن | نیاز به ارزیابی کافی؛ نخست جست‌وجوی کوچک ساده. | فصل؛ متن اصلی بازبینی نشده |
| 117 | مرجع | ASHA و زمان‌بندی ناهمزمان | موازی‌سازی محدود؛ SH سری ساده‌تر است. | فصل؛ متن اصلی بازبینی نشده |
| 118 | اختیاری | PB2 و تغییر تطبیقی ابرپارامتر | فرض مدل GP و سربار؛ تغییر learner را با اثر پاداش مخلوط نکنیم. | فصل؛ متن اصلی بازبینی نشده |
| 119 | اختیاری | تکامل جمعیتی هدایت‌شده با LLM | بهینه‌سازی hyperparameter به جای هدف پاداش؛ هزینه چند learner. | فصل؛ متن اصلی بازبینی نشده |
| 120 | روش‌شناسی | PRISMA-S و ثبت رشته جست‌وجو | تکمیل مرور رسمی لازم است. | فصل؛ متن اصلی بازبینی نشده |
| 121 | اقتباس | BAI تحت چند محدودیت منابع | بودجه زمان/گام/دیسک را مستقل نگه داریم؛ بازو RL غیرایستا است. | فصل؛ متن اصلی بازبینی نشده |
| 122 | مبانی | Track-and-Stop و fixed-confidence | توزیع بازو ثابت فرض می‌شود؛ checkpoint متغیر را بازوی ثابت نگیریم. | فصل؛ متن اصلی بازبینی نشده |
| 123 | اقتباس | توقف با اطمینان وابسته به نمونه | فروض تخمین ارزش مقاله باید با هدف انتخاب پاداش تطبیق داده شود. | فصل؛ متن اصلی بازبینی نشده |
| 124 | هسته | confidence sequences و کنترل نگاه‌های تکراری | فقط برای هدف ثابت و فرض‌های معتبر؛ سیاست‌های checkpoint مختلف جدا هستند. | فصل؛ متن اصلی بازبینی نشده |

## شش مدخل بانک قبلی که در فهرست شماره‌دار فصل یافت نشدند

| ID | عنوان | تصمیم | نقد | بازبینی |
|---|---|---|---|---|
| A02 | Adaptive Reward Design in Reinforcement Learning: A Taxonomy and Survey | زمینه | طبقه‌بندی نوع سازگاری پاداش؛ مرور، نه شواهد مستقل برتری. | [منبع](https://ijcai.org/proceedings/2026/863) |
| A05 | Reward Models in Deep Reinforcement Learning: A Survey | زمینه | تفکیک پاداش یادگرفتنی از کد؛ نیاز به بررسی متن اولیه. | فهرست BibTeX پیشین؛ نیازمند تطبیق |
| C03 | AutoReward: Closed-Loop Reward Design with Large Language Models for Autonomous Driving | مرجع | حلقه اصلاح رانندگی؛ همپوشانی با C04 و نسخه چاپی باید تطبیق داده شود. | فهرست BibTeX پیشین؛ نیازمند تطبیق |
| C07 | LLM-augmented hierarchical reinforcement learning for human-like decision-making of autonomous driving | اختیاری | هدایت سطح بالا؛ تغییر سیاست خارج از مقایسه خالص پاداش؛ متن محدود. | فهرست BibTeX پیشین؛ نیازمند تطبیق |
| C10 | Reward Shaping in Learning-Based Social Navigation Systems | زمینه | تحلیل ساختار پاداش و رفتار انسان؛ نسخه کامل نیازمند بازیابی. | فهرست BibTeX پیشین؛ نیازمند تطبیق |
| D02 | Speeding Up Automatic Hyperparameter Optimization of Deep Neural Networks by Extrapolation of Learning Curves | اختیاری | پیش‌بینی منحنی؛ انتقال از HPO به RL غیرایستا نیازمند آزمون. | فهرست BibTeX پیشین؛ نیازمند تطبیق |

## تصمیم معماری
- هسته ثابت: Native و Vanilla به عنوان خطوط مبنا؛ SAC و CrowdNav ثابت، قرارداد مستقل رخداد و evaluation، ثبت کامل هزینه.
- نمایش پاداش: اجزای نسخه‌دار و خالص، terminal ثابت در شاخه پژوهشی جدید؛ کنترل جداگانه برای اثر تغییر نمایش.
- بانک تجربه: داده واقعی، کلید هویت محیط و seed، reward-on-sample یا cache نسخه‌دار؛ بافر اختصاصی کوچک در کنار داده مشترک، learnerهای مستقل و سری.
- کنترل بودجه: شروع از Uniform و SH؛ تخصیص آموزش/ارزیابی/seed با تفکیک عدم قطعیت و سوگیری افق. حذف دائمی تنها با شواهد کالیبره؛ در غیر این صورت pause یا امتناع.
- اصلاح: شواهد عددی و تغییر محدود پاداش؛ مقایسه ادامه آموزش و تولید فرزند تحت هزینه برابر؛ انتقال Actor اختیاری، Critic تازه تا اثبات انتقال کامل.
- پذیرش: قید برخورد مستقل به همراه حد موفقیت، فاصله اطمینان و آزمون نهایی قفل‌شده. هیچ تضمین ایمنی واقعی از این طرح استنتاج نمی‌شود.
- نوآوری کاندیدا: کنترل ریسک تصمیم تخصیص منابع در جست‌وجوی پاداش با داده بازاستفاده‌شده؛ نه صرف ترکیب ماژول‌ها. ابتدا اثر replay و scheduler جداگانه آزموده شود.
- ریسک: همپوشانی با LaRes/ORSO/BAI؛ هزینه کالیبراسیون، اثر متقابل سیاست‌ها در بافر، تغییر هدف Critic و بودجه سخت‌افزاری.
- تصمیم: معماری برای طراحی GO، برای ادعای تازگی یا برتری NO-GO تا تکمیل شواهد.

## فهرست مرجع دقیق ۱۲۴ رکورد فصل (بدون اصلاح خودکار فراداده)

[1] R. Alyassi, C. Cadena, R. Riener, and D. Paez-Granados, “Social robot navigation: A review and benchmarking of learning-based methods,” Frontiers in Robotics and AI, vol. 12, art. 1658643, 2025. doi: 10.3389/frobt.2025.1658643.

[2] Y. F. Chen, M. Everett, M. Liu, and J. P. How, “Socially aware motion planning with deep reinforcement learning,” in Proc. IEEE/RSJ IROS, 2017. doi: 10.1109/IROS.2017.8202312.

[3] C. Chen, Y. Liu, S. Kreiss, and A. Alahi, “Crowd-robot interaction: Crowd-aware robot navigation with attention-based deep reinforcement learning,” in Proc. IEEE ICRA, 2019. doi: 10.1109/ICRA.2019.8794134.

[4] R. S. Sutton and A. G. Barto, Reinforcement Learning: An Introduction, 2nd ed. Cambridge, MA: MIT Press, 2018. ISBN: 9780262039246.

[5] T. Haarnoja, A. Zhou, P. Abbeel, and S. Levine, “Soft actor-critic: Off-policy maximum entropy deep reinforcement learning with a stochastic actor,” in Proc. ICML, PMLR, vol. 80, pp. 1861–1870, 2018.

[6] S. Fujimoto, H. van Hoof, and D. Meger, “Addressing function approximation error in actor-critic methods,” in Proc. ICML, PMLR, vol. 80, pp. 1587–1596, 2018.

[7] L. Tai, G. Paolo, and M. Liu, “Virtual-to-real deep reinforcement learning: Continuous control of mobile robots for mapless navigation,” in Proc. IEEE/RSJ IROS, 2017. doi: 10.1109/IROS.2017.8202134.

[8] S. Liu, P. Chang, W. Liang, N. Chakraborty, and K. Driggs-Campbell, “Decentralized structural-RNN for robot crowd navigation with deep reinforcement learning,” in Proc. IEEE ICRA, pp. 3517–3524, 2021. doi: 10.1109/ICRA48506.2021.9561595.

[9] A. Pan, K. Bhatia, and J. Steinhardt, “The effects of reward misspecification: Mapping and mitigating misaligned models,” in Proc. ICLR, 2022. arXiv:2201.03544.

[10] J. Skalse, N. H. R. Howe, D. Krasheninnikov, and D. Krueger, “Defining and characterizing reward hacking,” in Advances in Neural Information Processing Systems, vol. 35, 2022. arXiv:2209.13085 (revised 2025).

[11] L. L. D. Langosco, J. Koch, L. D. Sharkey, J. Pfau, and D. Krueger, “Goal misgeneralization in deep reinforcement learning,” in Proc. ICML, PMLR, vol. 162, pp. 12004–12019, 2022.

[12] D. Hadfield-Menell, S. Milli, P. Abbeel, S. Russell, and A. D. Dragan, “Inverse reward design,” in Advances in Neural Information Processing Systems, vol. 30, 2017. arXiv:1711.02827 (revised 2020).

[13] D. Amodei, C. Olah, J. Steinhardt, P. Christiano, J. Schulman, and D. Mané, “Concrete problems in AI safety,” arXiv:1606.06565, 2016. doi: 10.48550/arXiv.1606.06565.

[14] M. R. Khan, A. Mohd Ibrahim, S. Al Mahmud, F. A. Samat, F. Jasni, and M. I. Mardzuki, “Advancing mobile robot navigation with DRL and heuristic rewards: A comprehensive review,” Neurocomputing, vol. 652, art. 131036, 2025. doi: 10.1016/j.neucom.2025.131036.

[15] S. Booth, W. B. Knox, J. Shah, S. Niekum, P. Stone, and A. Allievi, “The perils of trial-and-error reward design: Misdesign through overfitting and invalid task specifications,” Proc. AAAI, vol. 37, no. 5, pp. 5920–5929, 2023. doi: 10.1609/aaai.v37i5.25733.

[16] W. Zhu et al., “Foundation-model-assisted reward design for reinforcement learning: A review of reward program synthesis, multimodal feedback, and trustworthiness,” Information, vol. 17, no. 9, art. 925, 2026. doi: 10.3390/info17090925.

[17] A. Moroncelli, V. Soni, M. Forgione, D. Piga, B. Spahiu, and L. Roveda, “The duality of generative AI and reinforcement learning in robotics: A review,” Information Fusion, vol. 129, art. 104003, May 2026. doi: 10.1016/j.inffus.2025.104003.

[18] W. Yu et al., “Language to Rewards for Robotic Skill Synthesis,” CoRL, PMLR 229:374–404, 2023. https://proceedings.mlr.press/v229/yu23a.html.

[19] T. Xie et al., “Text2Reward: Reward Shaping with Language Models for Reinforcement Learning,” ICLR, 2024. https://arxiv.org/abs/2309.11489.

[20] Y. J. Ma et al., “Eureka: Human-Level Reward Design via Coding Large Language Models,” ICLR, 2024. https://arxiv.org/abs/2310.12931.

[21] S. Sun et al., “A Large Language Model-Driven Reward Design Framework via Dynamic Feedback for Reinforcement Learning,” Knowledge-Based Systems 326:114065, 2025. https://arxiv.org/abs/2410.14660.

[22] C. B. C. Zhang et al., “ORSO: Accelerating Reward Design via Online Reward Selection and Policy Optimization,” ICLR, 2025. https://arxiv.org/abs/2410.13837.

[23] Z. Zhao et al., “EvoNav: Evolutionary Reward Function Design for Robot Navigation with Large Language Models,” arXiv:2605.11859 (preprint), 2026. https://arxiv.org/abs/2605.11859.

[24] Y. Yang et al., “Uncertainty-Aware Reward Design Process,” Transactions on Machine Learning Research, 2025. https://arxiv.org/abs/2507.02256.

[25] P. Li et al., “LaRes: Evolutionary Reinforcement Learning with LLM-based Adaptive Reward Search,” NeurIPS 38, pp. 26362–26390, 2025. https://proceedings.neurips.cc/paper_files/paper/2025/hash/21b5d3a17aa5525f30bfd2bc59ac3a48-Abstract-Conference.html.

[26] J. García and F. Fernández, “A comprehensive survey on safe reinforcement learning,” Journal of Machine Learning Research, vol. 16, no. 42, pp. 1437–1480, 2015. https://www.jmlr.org/papers/v16/garcia15a.html.

[27] J. Achiam, D. Held, A. Tamar, and P. Abbeel, “Constrained policy optimization,” in Proc. ICML, PMLR 70, pp. 22–31, 2017. https://proceedings.mlr.press/v70/achiam17a.html.

[28] C. Tessler, D. J. Mankowitz, and S. Mannor, “Reward constrained policy optimization,” in Proc. ICLR, 2019. arXiv:1805.11074. https://openreview.net/forum?id=SkfrvsA9FX.

[29] A. Ray, J. Achiam, and D. Amodei, “Benchmarking safe exploration in deep reinforcement learning,” OpenAI, research report, Nov. 2019. https://cdn.openai.com/safexp-short.pdf.

[30] J. Ji et al., “Safety-Gymnasium: A unified safe reinforcement learning benchmark,” in Advances in Neural Information Processing Systems, vol. 36, Datasets and Benchmarks Track, 2023. arXiv:2310.12567.

[31] A. Wachi, X. Shen, and Y. Sui, “A survey of constraint formulations in safe reinforcement learning,” in Proc. IJCAI-24, pp. 8262–8271, 2024. doi: 10.24963/ijcai.2024/913.

[32] C. Wohlin, “Guidelines for Snowballing in Systematic Literature Studies and a Replication in Software Engineering,” in Proc. 18th Int. Conf. Evaluation and Assessment in Software Engineering (EASE), 2014, art. 38, pp. 1–10. doi: 10.1145/2601248.2601268.

[33] B. Kitchenham and S. Charters, Guidelines for Performing Systematic Literature Reviews in Software Engineering, ver. 2.3, Keele University and University of Durham, EBSE Technical Report EBSE-2007-01, July 2007.

[34] M. J. Page et al., “The PRISMA 2020 statement: an updated guideline for reporting systematic reviews,” BMJ, vol. 372, n71, 2021. doi: 10.1136/bmj.n71.

[35] J. Schulman, F. Wolski, P. Dhariwal, A. Radford, and O. Klimov, “Proximal policy optimization algorithms,” arXiv:1707.06347, 2017. doi: 10.48550/arXiv.1707.06347.

[36] A. Y. Ng, D. Harada, and S. Russell, “Policy invariance under reward transformations: Theory and application to reward shaping,” in Proc. ICML, pp. 278–287, 1999.

[37] J. M. V. Skalse, M. Farrugia-Roberts, S. Russell, A. Abate, and A. Gleave, “Invariance in policy optimisation and partial identifiability in reward learning,” in Proc. ICML, PMLR, vol. 202, pp. 32033–32058, 2023.

[38] H. Sowerby, Z. Zhou, and M. L. Littman, “Designing rewards for fast learning,” arXiv:2205.15400, 2022. doi: 10.48550/arXiv.2205.15400.

[39] Z. Zhou, S. S. Raman, H. Sowerby, and M. L. Littman, “Tiered reward: Designing rewards for specification and fast learning of desired behavior,” Reinforcement Learning Journal, vol. 3, pp. 1265–1288, 2024.

[40] Y. Wang, Y. Xie, D. Xu, J. Shi, S. Fang, and W. Gui, “Heuristic dense reward shaping for learning-based map-free navigation of industrial automatic mobile robots,” ISA Transactions, vol. 156, pp. 579–596, 2025 (online Nov. 2024). doi: 10.1016/j.isatra.2024.10.026.

[41] A. G. Francis et al., “Principles and guidelines for evaluating social robot navigation algorithms,” ACM Transactions on Human-Robot Interaction, vol. 14, no. 2, art. 34, 2025. doi: 10.1145/3700599.

[42] A. Biswas, A. Wang, G. Silvera, A. Steinfeld, and H. Admoni, “SocNavBench: A grounded simulation testing framework for evaluating social navigation,” ACM Transactions on Human-Robot Interaction, 2021. doi: 10.1145/3476413.

[43] J. Kim, S. Kang, S. Yang, B. Kim, J. Yura, and D. Kim, “Transformable Gaussian reward function for socially aware navigation using deep reinforcement learning,” Sensors, vol. 24, no. 14, art. 4540, 2024. doi: 10.3390/s24144540.

[44] N. Pérez-Higueras, R. Otero, F. Caballero, and L. Merino, “HuNavSim: A ROS 2 human navigation simulator for benchmarking human-aware robot navigation,” IEEE Robotics and Automation Letters, vol. 8, no. 11, pp. 7130–7137, 2023. doi: 10.1109/LRA.2023.3316072.

[45] D. T. Nguyen, V. Shcherbyna, A. D. Duc, Z. Shen, and L. Kästner, “PEDS: Closed-loop benchmarking of social navigation across pedestrian behavior models,” IEEE Robotics and Automation Letters, accepted Oct. 14, 2026. doi: 10.1109/LRA.2026.3753872 (as listed by authors).

[46] Y. Cao et al., “Survey on large language model-enhanced reinforcement learning: Concept, taxonomy, and methods,” IEEE Transactions on Neural Networks and Learning Systems, vol. 36, no. 6, pp. 9737–9757, Jun. 2025. doi: 10.1109/TNNLS.2024.3497992.

[47] S. Schoepp et al., “The evolving landscape of LLM- and VLM-integrated reinforcement learning,” in Proc. IJCAI-25, pp. 10641–10649, 2025. doi: 10.24963/ijcai.2025/1181.

[48] G. Liang et al., “Robotic reward models in the foundation-model era: A survey and capability benchmark,” arXiv:2611.20741v1, Nov. 16, 2026 (preprint). https://arxiv.org/abs/2611.20741.

[49] M. Kwon et al., “Reward Design with Language Models,” ICLR, 2023. https://arxiv.org/abs/2303.00001.

[50] J. Song et al., “Self-Refined Large Language Model as Automated Reward Function Designer for Deep Reinforcement Learning in Robotics,” arXiv:2309.06687 (preprint), 2023. https://arxiv.org/abs/2309.06687.

[51] J. Perez et al., “LARG, Language-based Automatic Reward and Goal Generation,” arXiv:2306.10985 (preprint), 2023. https://arxiv.org/abs/2306.10985.

[52] Y. J. Ma et al., “DrEureka: Language Model Guided Sim-To-Real Transfer,” Robotics: Science and Systems, 2024. https://eureka-research.github.io/dr-eureka/.

[53] H. Li et al., “Auto MC-Reward: Automated Dense Reward Design with Large Language Models for Minecraft,” CVPR, 2024. https://arxiv.org/abs/2312.09238.

[54] Y. Zeng et al., “Learning Reward for Robot Skills Using Large Language Models via Self-Alignment,” ICML, PMLR 235:58366–58386, 2024. https://proceedings.mlr.press/v235/zeng24d.html.

[55] R. Hazra et al., “REvolve: Reward Evolution with Large Language Models using Human Feedback,” ICLR, 2025. https://arxiv.org/abs/2406.01309.

[56] P. Li et al., “R*: Efficient Reward Design via Reward Structure Evolution and Parameter Alignment Optimization with Large Language Models,” ICML, PMLR 267:34509–34527, 2025. https://proceedings.mlr.press/v267/li25v.html.

[57] N. Gao et al., “RF-Agent: Automated Reward Function Design via Language Agent Tree Search,” NeurIPS 38, 2025. https://proceedings.neurips.cc/paper_files/paper/2025/hash/fb9f53edbfd80b3a543f7963b63363ff-Abstract-Conference.html.

[58] Y. Deng et al., “Reward guidance for reinforcement learning tasks based on large language models: The LMGT framework,” Knowledge-Based Systems 322:113689, 2025. https://doi.org/10.1016/j.knosys.2025.113689.

[59] X. Zhu et al., “DyCoT-RE: Chain-of-Thought-enhanced LLM reward engineering with dual-dynamic optimization for reinforcement learning,” Neurocomputing 695:133945, 2026. https://doi.org/10.1016/j.neucom.2026.133945.

[60] C. Liu et al., “MLREF: Efficient Module Reuse for Reward Design in Reinforcement Learning via Large Language Models,” arXiv:2608.18827 (preprint), 2026. https://arxiv.org/abs/2608.18827.

[61] Y. Cao et al., “SD-KRE: A Method for Structural Decoupling and Knowledge Reuse Evolution of Reinforcement Learning Reward Functions Assisted by Large Language Models,” Computers, Materials & Continua 89(1), 2026. https://www.techscience.com/cmc/v89n1/68464/html.

[62] X. Zhang et al., “Progress Reward Model for Reinforcement Learning via Large Language Models,” NeurIPS 38, 2025. https://proceedings.neurips.cc/paper_files/paper/2025/hash/91b047c5f5bd41ef56bfaf4ad0bd19e3-Abstract-Conference.html.

[63] H. Lee et al., “Reward Design Agent for Reinforcement Learning,” Reinforcement Learning Journal 7, 2026. https://rlj.org/papers/lee2026reward.

[64] Y. Wang, Y. Tang, B. Liu, X. Liu, and D. Shang, “When LLM reward design fails: Diagnostic-driven refinement for sparse structured RL,” arXiv:2605.28918v2, Oct. 2026. https://arxiv.org/abs/2605.28918.

[65] P. F. Christiano et al., “Deep Reinforcement Learning from Human Preferences,” NeurIPS 30, 2017. https://arxiv.org/abs/1706.03741.

[66] D. Sadigh et al., “Active Preference-Based Learning of Reward Functions,” Robotics: Science and Systems XIII, 2017. https://www.roboticsproceedings.org/rss13/p53.html.

[67] B. Ibarz et al., “Reward Learning from Human Preferences and Demonstrations in Atari,” NeurIPS 31, 2018. https://arxiv.org/abs/1811.06521.

[68] D. S. Brown et al., “Extrapolating Beyond Suboptimal Demonstrations via Inverse Reinforcement Learning from Observations,” ICML, PMLR 97:783–792, 2019. https://proceedings.mlr.press/v97/brown19a.html.

[69] Y. Cui et al., “Can Foundation Models Perform Zero-Shot Task Specification For Robot Manipulation?,” L4DC, PMLR 168:893–905, 2022. https://proceedings.mlr.press/v168/cui22a.html.

[70] Y. Du et al., “Guiding Pretraining in Reinforcement Learning with Large Language Models,” ICML, PMLR 202:8657–8677, 2023. https://proceedings.mlr.press/v202/du23f.html.

[71] S. A. Sontakke et al., “RoboCLIP: One Demonstration is Enough to Learn Robot Policies,” NeurIPS 36, 2023. https://arxiv.org/abs/2310.07899.

[72] Y. J. Ma et al., “LIV: Language-Image Representations and Rewards for Robotic Control,” ICML, PMLR 202:23301–23320, 2023. https://proceedings.mlr.press/v202/ma23b.html.

[73] J. Rocamonde et al., “Vision-Language Models are Zero-Shot Reward Models for Reinforcement Learning,” ICLR, 2024. https://arxiv.org/abs/2310.12921.

[74] M. Klissarov et al., “Motif: Intrinsic Motivation from Artificial Intelligence Feedback,” ICLR, 2024. https://arxiv.org/abs/2310.00166.

[75] Y. Wang et al., “RL-VLM-F: Reinforcement Learning from Vision Language Foundation Model Feedback,” ICML, PMLR 235:51484–51501, 2024. https://proceedings.mlr.press/v235/wang24bn.html.

[76] D. Venuto et al., “Code as Reward: Empowering Reinforcement Learning with VLMs,” ICML, PMLR 235:49368–49387, 2024. https://proceedings.mlr.press/v235/venuto24a.html.

[77] T. Lee et al., “RoboReward: General-Purpose Vision-Language Reward Models for Robotics,” arXiv:2601.00675v2 (preprint), 2026. https://arxiv.org/abs/2601.00675v2.

[78] Y. Wu et al., “Large Reward Models: Generalizable Online Robot Reward Generation with Vision-Language Models,” arXiv:2603.16065v3 (preprint), 2026. https://arxiv.org/abs/2603.16065v3.

[79] D. Song et al., “VLM-Social-Nav: Socially Aware Robot Navigation Through Scoring Using Vision-Language Models,” IEEE Robotics and Automation Letters 10(1):508–515, 2025. https://doi.org/10.1109/LRA.2024.3511409.

[80] X. Han et al., “Generating and Evolving Reward Functions for Highway Driving with Large Language Models,” IEEE ITSC, pp. 831–836, 2024. https://doi.org/10.1109/ITSC58415.2024.10919977.

[81] G. Seneviratne et al., “HALO: Human Preference Aligned Offline Reward Learning for Robot Navigation,” CoRL, PMLR 305:3267–3284, 2025. https://proceedings.mlr.press/v305/seneviratne25a.html.

[82] Z. Chen et al., “Learning unknown reward function for drone navigation based on inverse deep reinforcement learning,” Neural Computing and Applications 38:51, 2026. https://doi.org/10.1007/s00521-025-11698-1.

[83] C. Tsourveloudis et al., “UAV Navigation using Reinforcement Learning: a Systematic Approach to Progressive Reward Function Design,” Journal of Intelligent & Robotic Systems 112:78, 2026. https://doi.org/10.1007/s10846-026-02408-7.

[84] A. Gleave, M. Dennis, S. Legg, S. Russell, and J. Leike, “Quantifying differences in reward functions,” in Proc. ICLR, 2021. https://arxiv.org/abs/2006.13900.

[85] R. Lu et al., “Discovery of the reward function for embodied reinforcement learning agents,” Nature Communications, vol. 16, art. 11064, 2025. doi: 10.1038/s41467-025-66009-y.

[86] B. Wulfe, A. Balakrishna, L. Ellis, J. Mercat, R. McAllister, and A. Gaidon, “Dynamics-aware comparison of learned reward functions,” in Proc. ICLR, 2022. https://arxiv.org/abs/2201.10081.

[87] J. Skalse, L. Farnik, S. R. Motwani, E. Jenner, A. Gleave, and A. Abate, “STARC: A general framework for quantifying differences between reward functions,” in Proc. ICLR, 2024. https://arxiv.org/abs/2309.15257.

[88] K. Swersky, J. Snoek, and R. P. Adams, “Freeze-thaw Bayesian optimization,” arXiv:1406.3896, 2014 (preprint). https://arxiv.org/abs/1406.3896.

[89] K. Jamieson and A. Talwalkar, “Non-stochastic best arm identification and hyperparameter optimization,” in Proc. AISTATS, PMLR 51, pp. 240–248, 2016. https://proceedings.mlr.press/v51/jamieson16.html.

[90] M. Jaderberg et al., “Population based training of neural networks,” arXiv:1711.09846, 2017 (preprint). https://arxiv.org/abs/1711.09846.

[91] K. Li and F. Li, “Multi-fidelity methods for optimization: A survey,” ACM Computing Surveys, 2026. doi: 10.1145/3801959.

[92] M. Andrychowicz et al., “Hindsight Experience Replay,” in NeurIPS, vol. 30, 2017. https://arxiv.org/abs/1707.01495.

[93] M. Uehara, C. Shi, and N. Kallus, “A Review of Off-Policy Evaluation in Reinforcement Learning,” Statistical Science, vol. 41, no. 3, 2026. doi: 10.1214/25-STS985 (author version arXiv:2212.06355, 2022).

[94] A. Barreto et al., “Successor Features for Transfer in Reinforcement Learning,” in NeurIPS, vol. 30, 2017. https://arxiv.org/abs/1606.05312.

[95] A. Kumar, A. Zhou, G. Tucker, and S. Levine, “Conservative Q-Learning for Offline Reinforcement Learning,” in NeurIPS, vol. 33, 2020. https://arxiv.org/abs/2006.04779.

[96] P. J. Ball, L. Smith, I. Kostrikov, and S. Levine, “Efficient Online Reinforcement Learning with Offline Data,” in Proc. ICML, PMLR 202, pp. 1577–1594, 2023. https://proceedings.mlr.press/v202/ball23a.html.

[97] K. Lee, L. M. Smith, and P. Abbeel, “PEBBLE: Feedback-Efficient Interactive Reinforcement Learning via Relabeling Experience and Unsupervised Pre-training,” in Proc. ICML, PMLR 139, pp. 6152–6163, 2021. https://proceedings.mlr.press/v139/lee21i.html.

[98] T. Schaul, D. Horgan, K. Gregor, and D. Silver, “Universal Value Function Approximators,” in Proc. ICML, PMLR 37, pp. 1312–1320, 2015. https://proceedings.mlr.press/v37/schaul15.html.

[99] S. Levine, A. Kumar, G. Tucker, and J. Fu, “Offline Reinforcement Learning: Tutorial, Review, and Perspectives on Open Problems,” arXiv:2005.01643, 2020. https://arxiv.org/abs/2005.01643.

[100] J. Fu, A. Kumar, O. Nachum, G. Tucker, and S. Levine, “D4RL: Datasets for Deep Data-Driven Reinforcement Learning,” arXiv:2004.07219, 2020 (v4, 2021). https://arxiv.org/abs/2004.07219.

[101] I. Kostrikov, A. Nair, and S. Levine, “Offline Reinforcement Learning with Implicit Q-Learning,” in ICLR, 2022. https://arxiv.org/abs/2110.06169.

[102] N. Jiang and L. Li, “Doubly Robust Off-policy Value Evaluation for Reinforcement Learning,” in Proc. ICML, PMLR 48, pp. 652–661, 2016. https://proceedings.mlr.press/v48/jiang16.html.

[103] A. Patterson, S. Neumann, M. White, and A. White, “Empirical design in reinforcement learning,” Journal of Machine Learning Research, vol. 25, no. 318, pp. 1–63, 2024. https://www.jmlr.org/papers/v25/23-0183.html.

[104] C. Colas, O. Sigaud, and P.-Y. Oudeyer, “How many random seeds? Statistical power analysis in deep reinforcement learning experiments,” arXiv:1806.08295v2, 2018 (preprint). doi: 10.48550/arXiv.1806.08295.

[105] P. Henderson, R. Islam, P. Bachman, J. Pineau, D. Precup, and D. Meger, “Deep reinforcement learning that matters,” in Proc. AAAI, vol. 32, no. 1, pp. 3207–3214, 2018. doi: 10.1609/aaai.v32i1.11694.

[106] R. Agarwal, M. Schwarzer, P. S. Castro, A. Courville, and M. G. Bellemare, “Deep reinforcement learning at the edge of the statistical precipice,” in Advances in Neural Information Processing Systems, vol. 34, 2021. https://arxiv.org/abs/2108.13264.

[107] N. Kallus and M. Uehara, “Double Reinforcement Learning for Efficient and Robust Off-Policy Evaluation,” in Proc. ICML, PMLR 119, pp. 5078–5088, 2020. https://proceedings.mlr.press/v119/kallus20b.html.

[108] R. Poiani, A. M. Metelli, and M. Restelli, “Multi-fidelity best-arm identification,” in NeurIPS, vol. 35, 2022. doi: 10.52202/068431-1298.

[109] R. Poiani, R. Degenne, E. Kaufmann, A. M. Metelli, and M. Restelli, “Optimal multi-fidelity best-arm identification,” in NeurIPS, vol. 37, pp. 121882–121927, 2024. doi: 10.52202/079017-3874.

[110] X. Ye et al., “LORD: Large Models Based Opposite Reward Design for Autonomous Driving,” WACV, pp. 5072–5081, 2025. https://doi.org/10.1109/WACV61041.2025.00496.

[111] Z. Huang et al., “VLM-RL: A Unified Vision Language Models and Reinforcement Learning Framework for Safe Autonomous Driving,” Transportation Research Part C: Emerging Technologies 180:105321, 2025. https://doi.org/10.1016/j.trc.2025.105321.

[112] L. Ge et al., “Designing Reward Functions Using Active Preference Learning for Reinforcement Learning in Autonomous Driving Navigation,” Applied Sciences 14(11):4845, 2024. https://doi.org/10.3390/app14114845.

[113] S. Xiao et al., “Guiding Reinforcement Learning with LLM Knowledge Reasoning Toward Safe End-to-End Autonomous Driving,” Electronics 15(21):5179, 2026. https://doi.org/10.3390/electronics15215179.

[114] Z. Wang, A. J. Wagenmaker, and K. Jamieson, “Best arm identification with safety constraints,” in Proc. AISTATS, PMLR 151, pp. 9114–9146, 2022. https://proceedings.mlr.press/v151/wang22h.html.

[115] L. Li, K. Jamieson, G. DeSalvo, A. Rostamizadeh, and A. Talwalkar, “Hyperband: A novel bandit-based approach to hyperparameter optimization,” JMLR, vol. 18, no. 185, pp. 1–52, 2018. https://jmlr.org/papers/v18/16-558.html.

[116] S. Falkner, A. Klein, and F. Hutter, “BOHB: Robust and efficient hyperparameter optimization at scale,” in Proc. ICML, PMLR 80, pp. 1437–1446, 2018. https://proceedings.mlr.press/v80/falkner18a.html.

[117] L. Li et al., “A system for massively parallel hyperparameter tuning,” in Proc. MLSys, vol. 2, 2020. https://arxiv.org/abs/1810.05934.

[118] J. Parker-Holder, V. Nguyen, and S. J. Roberts, “Provably efficient online hyperparameter optimization with population-based bandits,” in NeurIPS, vol. 33, 2020. https://arxiv.org/abs/2002.02518.

[119] M. T. A. Chowdhury et al., “LLM-guided population-based reinforcement learning: A scalable methodology for adaptive hyperparameter optimization,” MethodsX, vol. 16, art. 103879, 2026. doi: 10.1016/j.mex.2026.103879.

[120] M. L. Rethlefsen et al., “PRISMA-S: an extension to the PRISMA Statement for Reporting Literature Searches in Systematic Reviews,” Systematic Reviews, vol. 10, art. 39, 2021. doi: 10.1186/s13643-020-01542-z.

[121] Z. Li and W. C. Cheung, “Best arm identification with resource constraints,” in Proc. AISTATS, PMLR 238, pp. 253–261, 2024. https://proceedings.mlr.press/v238/li24c.html.

[122] A. Garivier and E. Kaufmann, “Optimal best arm identification with fixed confidence,” in Proc. COLT, PMLR 49, pp. 998–1027, 2016. https://proceedings.mlr.press/v49/garivier16a.html.

[123] E. Xia, K. Khamaru, M. J. Wainwright, and M. I. Jordan, “Instance-dependent confidence and early stopping for reinforcement learning,” JMLR, vol. 24, no. 392, pp. 1–43, 2023 (online Jan. 2024). https://www.jmlr.org/papers/v24/23-0646.html.

[124] S. R. Howard, A. Ramdas, J. McAuliffe, and J. Sekhon, “Time-uniform, nonparametric, nonasymptotic confidence sequences,” Annals of Statistics, vol. 49, no. 2, pp. 1055–1080, 2021. doi: 10.1214/20-AOS1991.
