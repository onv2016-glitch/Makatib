# إعداد Supabase Auth: استعادة كلمة المرور وتغيير الإيميل (المرحلة 8)

> **منقول من:** دليل التاجر الحر v78/v86، ومعدّل لمشروع `hisbat-mowardeen`.
>
> هذه إعدادات تضبطها أنت من لوحة Supabase. التطبيق لا يغيّر أي إعداد أمان، ولا يحتاج أي مفتاح سري.

## 1) روابط العودة المسموحة (مضبوطة عندك)
اللوحة: **Authentication → URL Configuration**

- **Site URL:** `https://onv2016-glitch.github.io/Makatib/`
- **Redirect URLs:** `https://onv2016-glitch.github.io/Makatib/**`

التطبيق يرسل رابط العودة = رابط الصفحة المفتوحة نفسها. أي رابط غير مسموح يرجعه Supabase إلى «Site URL».

## 2) البريد (SMTP خاص) — مُوصى به قبل العملاء
- **أين:** **Project Settings → Authentication → SMTP Settings**، أو **Authentication → Emails → SMTP**.
- **لماذا:** بريد Supabase الافتراضي للتجربة فقط، وعدد رسائله قليل جداً في الساعة (رسائل التسجيل والاستعادة وتغيير الإيميل).
- **ماذا تفعل:** فعّل **Enable Custom SMTP** واملأ:

| الحقل | القيمة |
|---|---|
| Sender email | بريد الإرسال، مثل `no-reply@نطاقك` |
| Sender name | `حسبة الموردين` |
| Host / Port | من مزوّد البريد (Zoho أو Google Workspace أو Brevo أو Resend)، والمنفذ عادة 465 أو 587 |
| Username / Password | من مزوّد البريد |

كلمة مرور SMTP تُكتب في لوحة Supabase فقط، لا في التطبيق ولا في رسالة.

## 3) قالب رسالة الاستعادة بالعربي
اللوحة: **Authentication → Emails → Templates → Reset Password**

**الموضوع (Subject):**
```
استعادة كلمة المرور — حسبة الموردين
```

**النص (Message body):**
```html
<div dir="rtl" style="font-family:Tahoma,Arial,sans-serif;font-size:16px;line-height:1.8;color:#1c2a1f;text-align:right">
  <h2 style="margin:0 0 12px;color:#1f7a3f">حسبة الموردين</h2>
  <p>مرحباً،</p>
  <p>وصلنا طلب لتعيين كلمة مرور جديدة لحسابك (<b dir="ltr">{{ .Email }}</b>).</p>
  <p style="margin:22px 0">
    <a href="{{ .ConfirmationURL }}" style="background:#1f7a3f;color:#fff;padding:12px 22px;border-radius:10px;text-decoration:none;font-weight:bold">تعيين كلمة مرور جديدة</a>
  </p>
  <p>افتح الرابط على الجهاز الذي تستخدم فيه البرنامج. الرابط يعمل مرة واحدة ولمدة محدودة.</p>
  <p>إذا لم تطلب ذلك فتجاهل هذه الرسالة، وكلمة مرورك الحالية تبقى كما هي.</p>
  <p style="color:#69786b;font-size:13px;margin-top:24px">عين للبرمجيات</p>
</div>
```

لا تغيّر `{{ .ConfirmationURL }}`: هذا هو الرابط الذي يرجع للتطبيق.

## 4) تغيير الإيميل
- **Authentication → Providers → Email → Secure email change:** يبقى **مفعّلاً** (الافتراضي). يرسل رابطاً للإيميل القديم وآخر للجديد، ولا يتغيّر الإيميل قبل التأكيدين.
- **اختياري:** قالب **Change Email Address** بالعربي بنفس شكل القالب أعلاه.

## 5) التجربة
1. **استعادة كلمة المرور:**
   - من شاشة الدخول اضغط «نسيت كلمة المرور؟»، واكتب إيميلك.
   - افتح الرسالة على نفس الجهاز، فيفتح التطبيق على «كلمة مرور جديدة».
   - احفظها، ثم ادخل بها.
   - افتح الرابط نفسه مرة ثانية: يجب أن تظهر «رابط الاستعادة منتهٍ أو غير صالح».
2. **تغيير الإيميل:**
   - من قائمة الحساب (👤) اضغط «تغيير الإيميل»، واكتب الجديد وكلمة المرور الحالية.
   - افتح الرابطين: رابط الإيميل القديم ورابط الجديد.
   - بعد الثاني تظهر «تم تغيير الإيميل».
