# Repository independence and installation

The independent wheel process used isolated Python, a distinct working folder and local package/RVO2 binary origins. It completed train/resume/validate and read the archive. Every installed package Python source file and the corresponding wheel entry matched the current checkout bytes. No external data or live service was observed on the execution path. The Python base installation and compatible C++ runtime DLLs are necessary. Run manifests and CLI config remain local inputs. This is equivalent import isolation and can be repeated without moving the original repository. The opt-in reference comparison remains an explicit exception.

## تفصیل مستند در گزارش مبنا

### ۲۲. استقلال مخزن

در مسیر train/validate import مربوط به CARD++ یافت نشد. اجرای جدا با `python -I -B` از پوشهٔ کاری مستقل و نصب wheel، بدون مسیر import مرجع، CLI train/resume/validate و شمارش آرشیو را گذراند. در ۴۴ مسیر source/runtime بررسی‌شده reparse point دیده نشد و metadata نصب، editable نبود. bootstrap پروژه به Git در runtime متکی نیست. آزمون مقایسهٔ `reference_parity.py` عمداً مسیر اصلی را فقط برای اجرای مقایسه می‌گیرد. dependencyهای محلی شامل محیط Python، wheel بومی RVO2، DLLهای runtime و فایل config هستند. سقف طول مسیر ویندوز همین‌جا اثر اجرایی داشت. نصب و parity روی میزبان دیگر به بازسازی و آزمون پشته نیاز دارد. [آزمون استقلال](INDEPENDENCE_AUDIT.md) · [رسید مسیرها](evidence/isolation.json)
