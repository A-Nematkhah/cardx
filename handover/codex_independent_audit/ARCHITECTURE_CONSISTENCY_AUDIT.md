# سازگاری معماری و منشأ الگوریتمی

## سازوکارهای موجود

Event-Aware مرز factual یکپارچه را از shaping جدا می‌کند. خطر با رخداد Native یا هم‌پوشانی هندسی، موفقیت پاک در سطح اپیزود و timeout در replay تعریف می‌شوند. clip پیشرفت وزن ثابت دارد و PBRS تضمین‌کنندهٔ invariance نیست. طراحی این لایه، SAC مستقل و ارزیابی مستقل برای ساخت مرجع قابل‌اندازه‌گیری لازم‌اند. گزارش عملکرد همهٔ پنل‌ها باید موفقیت، safety و هزینه را با هم نگه دارد.

تولید LLM و پالایش در Vanilla Mock شواهد مهندسی دارند. مدل خارجی و تأثیر علی پالایش انتخابی مجهول است. Shared Experience یک انتخاب اختیاری برای H1 است. مسیر standalone بدون donor کار می‌کند. ادامهٔ checkpoint شرط لازم ارزیابی progressive است. کالیبراسیون نرخ حذف دیرآموز، قیود ریسک و برتری نسبت به بودجه‌بندی یکنواخت هنوز شواهد کافی ندارند. کنترل‌کننده فقط وقتی برای تز مصرف محاسباتی مفید است که TRAIN/EVALUATE/ADD_SEED هزینه‌های واقعی و uncertainty مستقل را وارد کند و در برابر کنترل‌های هم‌بودجه آزموده شود.

## بازبینی منبع بالا‌دست

| مرجع و pin | مسیر بررسی‌شده | اقتباس CARD-X |
|---|---|---|
| LaRes ba7f452b7bec472854a35329394042778a71d37f | LaRes_from_scratch.py:125,531–541,677–762,819–858 جمع‌آوری چند policy و بازبرچسب‌گذاری کانال‌ها. replay_buffer.py:26–59 انتخاب کانال به‌ازای worker. مقاله و ضمیمه انتقال و Thompson sampling را همراه مقیاس‌بندی مطرح می‌کنند | نسبت ثابت own/donor با بانک ثابت و برچسب deterministic. انتقال Actor/Critic و طرح انتخاب LaRes در مقایسهٔ A/B پیاده نشده‌اند. sharing و relabel به‌خودی‌خود نوآوری نیستند. [مقاله و ضمیمه](https://proceedings.neurips.cc/paper_files/paper/2025/file/21b5d3a17aa5525f30bfd2bc59ac3a48-Paper-Conference.pdf) |
| B-Pref/PEBBLE f3ece2ecf04b5d11b276d9bbb19b8004c29429d1 | train_PEBBLE.py:244–253,283 و replay_buffer.py بازبرچسب با reward predictor و reset critic. config/train_PEBBLE.yaml:11,17 مقدار ۵۰۰۰ اکتشاف و ۱۰۰ update برای reset | CARD-X فرمول ثابت را هنگام نمونه‌گیری اجرا و cache می‌کند. استفاده از پسند انسانی، reward model و pretraining جزو این اجرا نیست. انتشار B-Pref مرجع کد رسمی متأخر است. [PEBBLE](https://arxiv.org/abs/2106.05091) · [B-Pref](https://arxiv.org/abs/2111.03026) |
| RLPD c90fd4baf28c9c9ef40a81460a2e395092844f88 | train_finetuning.py:36,53,184–195 نسبت offline پیش‌فرض ۰٫۵، UTD و batching. configs/rlpd_config.py:7–9 ensemble ده Q و layer norm | اقتباس مفهومی ترکیب دو منبع در SB3. جابه‌جایی reward، architecture و hyperparameterهای RLPD بازتولید نشده‌اند. [مقاله و فایل PDF](https://proceedings.mlr.press/v202/ball23a.html) |

سه checkout در pin فهرست محلی قرار داشتند و مجوز root در index MIT ثبت شده است. برای کپی قطعه‌ای باید license همان فایل و notice حفظ شود، به‌ویژه در زیرشاخه‌های دارای مجوز تو‌در‌تو B-Pref. اصلاحات ممیزی در publication و هویت هستند و هیچ کد بالا‌دستی را به runtime وارد نکرده‌اند. بررسی مجدد اجرای benchmarkهای بالا‌دست انجام نشد.

مرز نوآوری محتمل آزمایش H3 با تخصیص مشترک تحت هزینه و ریسک کالیبره، و در H1 اندازه‌گیری علی مستقل از انتقال شبکه و با احتساب donor است. مقایسهٔ H3 با LaRes، ORSO و سیاست ساده باید پیش از ادعای نوآوری و کاهش هزینه مشخص شود. هدف فعلی ۲۵۰k تا ۳۰۰k افق اکتشافی است. نتایج منفی ۲۵k و دو اجرای ۱۰۰k حذف زودهنگام reward را کالیبره نمی‌کنند.
