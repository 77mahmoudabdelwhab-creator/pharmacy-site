# رفع المشروع على GitHub (الكود + تحميل البرنامج)

## 1) إنشاء المستودع
1. ادخل <https://github.com> وسجّل حساباً مجانياً.
2. **New repository** ← الاسم مثلاً `pharmacy-system` ← **Public** (عام) ← من **Add license** اختر **GNU General Public License v3.0**
   (لازم بسبب مكتبة PyQt5؛ شرح في `README.md`) ← **Create repository**.

## 2) رفع الملفات
من صفحة المستودع: **Add file ← Upload files** واسحب هذه العناصر (من مجلد المشروع):
`pharmacy_app.py` · `assets/` · `customer_site/` · `cloud/` · `tests/` · `README.md` · `CUSTOMER_PAGE_SETUP.md` ·
`GITHUB_GUIDE.md` · `requirements.txt` · `run.bat` · `build.bat` · `setup_env.bat` · `.gitignore`

**لا ترفع:** مجلد `dist/` (فيه الـ exe، يُرفع في الخطوة 3) ولا أي ملف `cloud.json` أو `*.db` (فيهم مفتاح سري وبيانات).
الملف `customer_site/config.js` يحتوي المفتاح **العام** فقط ورقم الصيدلية، وهذا مقصود. لا تضع فيه مفتاح `service_role` أبداً.

## 3) تحميل البرنامج للناس (Release)
1. من المستودع: **Releases ← Create a new release**.
2. Tag: `v1.0` ← عنوان: "الإصدار الأول".
3. اسحب `AhmedElOmdaPharmacy.exe` (من `dist/`) إلى خانة الملفات ← **Publish release**.
4. رابط التحميل المباشر يظهر في الصفحة؛ شاركه.

ملاحظة: ويندوز قد يعرض تحذير **SmartScreen** لأن الملف غير موقّع رقمياً. اضغط *More info ← Run anyway*. التوقيع الرقمي مدفوع.

## 4) تعديل الكود لاحقاً
عدّل `pharmacy_app.py` وشغّل `build.bat` لينتج exe جديد، ثم أنشئ Release جديداً (`v1.1` ...).
أي شخص يقدر يعمل **Fork** ويعدّل نسخته، وهذا مسموح بالترخيص.

## 5) نشر صفحة العملاء من GitHub (اختياري)
يوفّر GitHub Pages استضافة مجانية للمستودعات العامة، لكنه يقرأ من جذر المستودع أو من مجلد اسمه `docs` فقط.
فإما تعيد تسمية `customer_site` إلى `docs` ثم **Settings ← Pages ← Branch: main /docs**، أو تستخدم Netlify (أسهل: اسحب المجلد).
