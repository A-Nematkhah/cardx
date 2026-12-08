# دفتر فرضیه‌ها و مقایسهٔ نوآوری

**وضعیت همهٔ فرضیه‌ها: پیشنهاد پژوهشی، باز.** منابع زیر برای تعیین نزدیک‌ترین مقایسه‌ها ثبت شدند. مرور کامل متون، بازتولید روش‌ها و ادعای تقدم پژوهشی در Phase 0 انجام نشده است. دامنهٔ فعلی عوامل تفاوت را مشخص می‌کند تا پیش از freeze مستقلاً بررسی شوند.

| فرضیه | مقایسه و محل شاهد اولیه | تفاوت مورد آزمون و شرط ابطال |
|---|---|---|
| H1 استفادهٔ دوباره از تجربه | LaRes، چکیدهٔ رسمی، متن اصلی بخش روش و جمع‌بندی ص. ۱۰، shared buffer، انتقال و تخصیص interaction. [LaRes](https://proceedings.neurips.cc/paper_files/paper/2025/hash/21b5d3a17aa5525f30bfd2bc59ac3a48-Abstract-Conference.html) | در H10، replay factual با relabel دقیق برای علت‌یابی صرفه‌جویی، با کنترل تعداد update و هزینهٔ donor. صرف اشتراک داده نوآوری نیست. اگر اثر تحت budget واقعی از بین برود یا ریسک بیشتر شود، H1 رد می‌شود. |
| H2 آموزش تدریجی | ORSO، چکیده و شرح انتخاب آنلاین پاداش در مقاله. [ORSO](https://arxiv.org/abs/2410.13837) | ادامهٔ همان learner و افق ثابت با برآورد false elimination دیرآموزها و هزینهٔ restore. برتری لازم است روی خانواده‌های مستقل نیز دیده شود. برابری روش ساده یا حذف دیرآموزها فرضیه را ابطال می‌کند. |
| H3 تخصیص مشترک هزینه با قید ریسک | LaRes و ORSO برای همپوشانی معماری. Poiani و همکاران، چکیده و صورت‌بندی fidelity پرهزینه/کم‌هزینه. Wang و همکاران، چکیده و صورت‌بندی ایمنی در exploration. Mussi و همکاران، چکیده و فرض روند صعودی. [Multi-Fidelity](https://proceedings.neurips.cc/paper_files/paper/2024/hash/dc9e095f668044e7a0909a4ea3926beb-Abstract-Conference.html) · [Safe BAI](https://proceedings.mlr.press/v151/wang22h.html) · [Rising Bandits](https://proceedings.mlr.press/v235/mussi24b.html) | تصمیم مشترک `TRAIN/EVALUATE/ADD_SEED` با تفکیک نویز اپیزود، seed و پیش‌بینی افق، همراه با abstention و هزینهٔ فرایند. سیاست متغیر checkpoint لزوماً بازوی ساکن یا همواره صعودی نیست. اگر کنترل ساده پوشش یا frontier یکسان داشته باشد یا قید ریسک کالیبره نشود، H3 رد یا محدود می‌شود. |
| H4 طراحی مؤلفه‌ای | تولید پاداش و اصلاح در Text2Reward و Eureka به‌عنوان پایه. نگاشت MLREF و SD-KRE به متن اولیه برای بررسی آینده باز است. [Text2Reward](https://arxiv.org/abs/2309.11489) · [Eureka](https://arxiv.org/abs/2310.12931) | نسخهٔ مستقل هر مؤلفه و امکان تفسیر و آزمون parity به‌عنوان فرض مهندسی. محدودیت بیان، افت کیفیت و هزینهٔ بالاتر ابطال‌کننده‌اند. |
| H5 پالایش گزینشی | Eureka و Text2Reward از بازخورد و تولید مجدد برای مقایسهٔ خط مبنا استفاده می‌کنند. [Eureka](https://arxiv.org/abs/2310.12931) · [Text2Reward](https://arxiv.org/abs/2309.11489) | آزمون تصمیم refine در برابر ادامهٔ والدِ هم‌بودجه، با تکرار مستقل و هزینهٔ همهٔ تلاش‌ها. تفاوتی که فقط از آموزش بیشتر ناشی شود فرضیه را پشتیبانی نمی‌کند. |

پیش از freeze کنترل‌کننده، مقایسهٔ متن کامل LaRes/ORSO و صورت‌بندی‌های نزدیک، ماتریس تفاوت نسخه‌دار و کنترل هم‌بودجه روی خانوادهٔ پاداش جداگانه لازم است. شاهد مهندسی Vanilla فقط baseline لازم برای تعریف این کنترل‌هاست. [طرح جامع](MASTER_IMPLEMENTATION_PLAN.md)

## Permanent upstream research library

Use `D:\Thesis\Implementation\cardx_upstream\REPOSITORY_INDEX.csv` to resolve paper identity, source evidence, the reviewed path and
the local commit before citing or adapting code. See the [upstream research
register](UPSTREAM_RESEARCH_REGISTER.md) for phase-specific pointers. The source
audit still needs the actual paths, effective settings, license scope and
deviations for the component being evaluated.
