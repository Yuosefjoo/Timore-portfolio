# TIMORE — Bilingual Portfolio, Admin CMS & AI Assistant

موقع بورتفوليو عصري ثنائي اللغة (عربي / إنجليزي) لمصمم الجرافيك **TIMORE**، مصمم بترانزيشن غير تقليدية (شريط عرض متحرك + Contrast-Flip بين الفاتح والداكن + انتقال دائري للمشاريع)، مع لوحة تحكم سرية (`/admin`)، مساعد ذكي على الموقع، وواجهة جاهزة لربط واتساب في المرحلة التانية.

---

## التشغيل المحلي على جهازك (Local Run)

افتح PowerShell أو Terminal داخل مجلد المشروع وشغّل:

```powershell
python app.py
```

بعدها افتح المتصفح على:
- **الموقع الرئيسي:** `http://127.0.0.1:8000`
- **لوحة التحكم السرية:** `http://127.0.0.1:8000/admin`
  - اسم المستخدم الافتراضي: `timore`
  - كلمة المرور الافتراضية: `timore2026`
  - *(يُنصح بتغييرها في ملف `.env` قبل الرفع أونلاين)*

---

## الرفع على GitHub + Vercel + Supabase (أونلاين مجاناً)

1. انسخ `.env.example` إلى `.env` وعدّل كلمة السر.
2. ارفع مجلد المشروع على **GitHub** (حتى من المتصفح مباشرة بدون Git CLI).
3. اربط الـ Repository بمنصة **Vercel** (أو **Render**) — ملف `vercel.json` و `requirements.txt` جاهزين.
4. لحفظ الصور والتعديلات أونلاين بشكل دائم (بدل التخزين المؤقت للسيرفر):
   - أنشئ مشروع مجاني على **Supabase**.
   - أنشئ جدول `portfolio_state` (`id text primary key`, `payload jsonb`) و Bucket عام باسم `portfolio-media`.
   - أضف `SUPABASE_URL` و `SUPABASE_SERVICE_KEY` في إعدادات Environment Variables على Vercel.

---

## المرحلة التانية: المساعد الذكي + التعديل من الواتساب

- **المساعد الذكي على الموقع (`/api/chat`):** شغال فوراً بردود ذكية مبنية على بيانات الباقات والأسعار الحقيقية، ولو أضفت `GEMINI_API_KEY` أو `OPENAI_API_KEY` يتحول لمحادثة ذكاء اصطناعي كاملة.
- **التعديل عبر واتساب (`/api/whatsapp/webhook`):**
  - تقدر تجرب أوامر التعديل من داخل تبويب **"المساعد والواتساب AI"** في `/admin`.
  - لربط رقم واتساب فعلي 24/7: أضف `WHATSAPP_ACCESS_TOKEN` و `WHATSAPP_PHONE_NUMBER_ID` و `WHATSAPP_ALLOWED_NUMBERS` في متغيرات البيئة واربط Webhook URL بتاع موقعك على Meta Developer Console.
