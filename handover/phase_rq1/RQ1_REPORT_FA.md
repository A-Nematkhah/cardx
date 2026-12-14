# گزارش مهندسی RQ-1 (اصلاح‌شده پس از بازبینی مستقل)

<div dir="rtl" lang="fa">

**زمان اصلاح:** <code dir="ltr">2026-12-09T10:19:00+03:30</code>  
**مرز:** <code dir="ltr">WAIT_AT_RQ1_CORRECTED_CLAIMS_AND_DRAFT_AUTH_REQUEST</code>  
**شواهد قبلی:** حفظ شده‌اند (<code dir="ltr">evidence/</code>).

## خلاصه

پاداش رویدادآگاه در محدودهٔ تأییدشده پذیرفته شد (صحت آرشیو و صفر اختلاف float32 روی ۲۵۶ انتقال).
با این حال چند ادعای پذیرش اولیه بیش از حد بودند و اصلاح شدند.

آرشیو خام ۲۵۶تایی: ۱۶ ناامن، ۸ برخورد Native، **صفر موفقیت**، **صفر timeout**.

## تصمیم‌های اصلاح‌شده

| مؤلفه | تصمیم اصلاح‌شده |
| --- | --- |
| ABI / fixed-task (محدودهٔ تأییدشده) | GO |
| برابری آنلاین/آفلاین float32 | GO |
| رگرسیون Native/عددی | CONDITIONAL_GO_LIMITED |
| هدف SAC / ماسک timeout | GO (عمدتاً آفلاین؛ آرشیو آنلاین timeout نداشت) |
| Shared Replay | CONDITIONAL_GO_ENGINEERING_PARTIAL |
| تراکنش چک‌پوینت | CONDITIONAL_GO_ORDINARY_PATH_PARTIAL_SHARED |
| ادامهٔ بین‌فرآیندی به‌عنوان ادامهٔ دقیق | NO_GO_AS_EXACT_CONTINUATION |
| ابزار دقیق منابع (دفترکل والد) | CONDITIONAL_GO_PARENT_LEDGER_INCOMPLETE |
| برتری علمی / H1 / صرفه‌جویی | NOT_CLAIMED / NOT_VERIFIED |

## اولویت مسیر RQ-2

هدف فوری منحنی یادگیری بلندمدت برای پاداش متعادل است.
RQ-2 فقط SAC مستقل معمولی است؛ کمبودهای اختصاصی SharedReplayBuffer نباید RQ-2 را مسدود کنند، اما برای بازصلاحیت آیندهٔ H1 همچنان **مسدودکنندهٔ اجباری و حل‌نشده** هستند.

## بسته‌های کاری (پیش‌نویس — بدون مجوز)

- **A:** احراز ادامهٔ دقیق standalone (سقف پیشنهادی: آموزش ۲۵۶، بازسازی ۱۲۸، دیوار ۱۵ دقیقه).
- **B:** اسکات علمی ۳۰۰هزار — فقط پس از عبور A + پیش‌پرواز standalone + **مجوز جداگانهٔ صریح** برای B.
- اجرای A یا B در این نوبت انجام نشد.

مراجع: <code dir="ltr">RQ1_ACCEPTANCE_CORRECTION.json</code>،
<code dir="ltr">SHARED_ENGINEERING_H1_BLOCKERS.md</code>،
<code dir="ltr">AUTHORIZATION_REQUEST_A_AND_B.json</code>.

</div>
