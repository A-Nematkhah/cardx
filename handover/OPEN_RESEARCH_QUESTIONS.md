# Open research questions

Can Native achieve stable H10 learning under a predefined multi-seed compute budget? How sensitive are results to the evaluation timing convention and to loss of knowledge of all human positions? How much does observational coverage limit counterfactual reward selection? Which cost measure best captures benefit when environmental steps, update count, CPU cost and candidate evaluation diverge?

## تفصیل مستند در گزارش مبنا

### ۲۸. گام‌های بعدی پژوهش

۱. پیش از مقایسه، benchmark Native H10 را با تعریف تقدم timeout/برخورد، budget ثابت، چند seed آموزشی و سناریوهای توسعه با رزرو ثبت‌شده تثبیت کنید. منحنی یادگیری، CPU-second، هزینهٔ save و eval، پوشش سناریو و عدم‌قطعیت را گزارش کنید.

۲. آزمایش بازیابی در وقفهٔ کنترل‌شده و طول مسیرهای رایج Windows را اضافه کنید. حکم cross-machine و سازگاری changed-reward به شاهد مستقل نیاز دارند.

۳. در پژوهش relabeling، ابتدا چند تابع قابل محاسبهٔ offline و testهای توافق online/offline تعیین کنید. قید اطلاعاتی state و کیفیت پوشش دادهٔ off-policy را پیش از اجرای چندنامزدی ثابت کنید.

۴. پیش از ادعای برتری علمی، Native بازآموزی‌شده و کنترل‌های بودجه‌ای را با سناریو و seed جفت، سنجه‌های مستقل و بازه‌های عدم‌قطعیت مقایسه کنید. سابقهٔ CARD++ برای فرضیه و تنظیم pilot قابل استفاده است و وزن‌ها یا نرخ موفقیت تاریخی مستقیماً شاهد عملکرد CARD-X نیستند. [مبنای علمی](SCIENTIFIC_BASELINE.md) · [پرسش‌های باز](OPEN_RESEARCH_QUESTIONS.md)
