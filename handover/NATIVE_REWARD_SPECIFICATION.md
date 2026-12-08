# Native reward specification

NATIVE_REWARD_SOURCE.py contains the complete executable source of the production method, with imports supplied by the packaged simulator. The direct conformance probe confirms the eight requested cases plus timeout precedence and a floating-point boundary case. A constructed decimal 0.25 separation can round slightly below the threshold and take the Danger branch.

## تفصیل مستند در گزارش مبنا

### ۱۰. پاداش Native

با `c_t=min_i(||p_t-h_{i,t}||-r_r-r_i)`، `d_t=||p_t-g||` و `P` برابر منفی آخرین فاصلهٔ ذخیره‌شده، ترتیب شاخه‌ها چنین است:

| شرط به ترتیب اولویت | پاداش | اثر و حالت |
|---|---|---|
| `t≥49 s` | `0` | توقف افق. می‌تواند برخورد یا هدف همزمان را در پرچم simulator بپوشاند |
| `c_t<0` | `-20` | جریمهٔ برخورد گسسته و پایان |
| `d_t<0.3 m` | `+10` | پاداش هدف و پایان |
| `c_t<0.25 m` | `10×0.25×(c_t-0.25)` | جریمهٔ نزدیکی پیش از گام. `P` ثابت می‌ماند |
| حالات دیگر | `2×(-d_t-P)` | پیشرفت مثبت و دورشدن منفی. سپس `P←-d_t` |

در reset، `P=-d_0` است. نخستین حرکت امن می‌تواند پاداش صفر بگیرد زیرا پاداش پیش از استفاده از همان فرمان محاسبه می‌شود. توقف پس از پیشرفت قبلی ممکن است هنوز اثر پیشرفت قبلی را حمل کند و پس از خروج از خطر پیشرفت می‌تواند نسبت به آخرین گام امن تجمیع شده باشد. برش، نرمال‌سازی و ضریب مستقیم γ در Native فعال نیست. `γ=.99` در SAC آینده را تنزیل می‌کند و فرم Native برابر شکل‌دهی استاندارد `γΦ(s')−Φ(s)` نیست. در فراخوانی مستقیم کد، هدف ۱۰، حرکت عادی حدود ۰٫۲، پیشرفت ۰٫۵، دورشدن −۰٫۵، توقف ۰، فاصلهٔ ۰٫۱۰ متر −۰٫۳۷۵، برخورد −۲۰ و timeout صفر شد. [پیاده‌سازی Native:465–561](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py#L465) · [نمونه‌های اجرا](NATIVE_REWARD_EXAMPLES.csv)
