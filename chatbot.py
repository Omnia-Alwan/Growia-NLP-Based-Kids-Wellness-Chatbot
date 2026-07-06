"""
╔══════════════════════════════════════════════════════════════╗
║           Growia AI ChatBot — chatbot.py                     ║
║  وظيفة: تحميل النموذج المدرّب والرد على رسائل المستخدم      ║
║  يعمل: CLI مباشر  +  مكتبة تُستدعى من app.py               ║
╚══════════════════════════════════════════════════════════════╝
"""

# ── 1. استيراد المكتبات ───────────────────────────────────────────────────────
import json        # قراءة intents.json للحصول على الردود
import pickle      # تحميل model.pkl و words.pkl و classes.pkl
import random      # اختيار رد عشوائي من قائمة الردود
import re          # تنظيف نص المستخدم
import os          # التحقق من وجود الملفات
import sys         # الخروج عند الخطأ الحرج


# ── 2. ثوابت المسارات ────────────────────────────────────────────────────────
MODEL_PATH   = "model.pkl"      # النموذج المدرّب (Pipeline كامل)
WORDS_PATH   = "words.pkl"      # قائمة الكلمات الفريدة من التدريب
CLASSES_PATH = "classes.pkl"    # قائمة الـ tags / intents
INTENTS_PATH = "intents.json"   # ملف الردود الأصلي

# حد أدنى للثقة — لو النموذج أقل من هذه النسبة يُعتبر "لا يعرف"
CONFIDENCE_THRESHOLD = 0.30


# ── 3. متغيرات الحالة (Singletons) ───────────────────────────────────────────
# نحمّل مرة واحدة فقط في الذاكرة لتسريع كل الطلبات التالية
_pipeline  = None   # نموذج sklearn Pipeline
_words     = None   # list[str]  — الكلمات
_classes   = None   # list[str]  — الـ tags
_intents   = None   # dict       — محتوى intents.json


# ── 4. التحقق من وجود الملفات الضرورية ──────────────────────────────────────
def _check_files() -> None:
    """
    يتحقق أن الملفات الأربعة موجودة قبل تحميلها.
    لو model.pkl غير موجود → يطلب تشغيل train.py أولاً.
    """
    required = {
        MODEL_PATH:   "python train.py",
        WORDS_PATH:   "python train.py",
        CLASSES_PATH: "python train.py",
        INTENTS_PATH: "تأكد من وجود intents.json في نفس المجلد",
    }
    missing = []
    for path, fix in required.items():
        if not os.path.exists(path):
            missing.append(f"   ❌ {path}  ←  الحل: {fix}")

    if missing:
        print("\n⚠️  ملفات مفقودة:")
        print("\n".join(missing))
        sys.exit(1)


# ── 5. تحميل النموذج والبيانات ───────────────────────────────────────────────
def _load_all() -> None:
    """
    تحميل كل الملفات إلى الذاكرة (مرة واحدة فقط).
    يستخدم نمط Singleton — لو محمّل مسبقاً لا يُعاد التحميل.
    """
    global _pipeline, _words, _classes, _intents

    # لو محمّل بالفعل، لا تفعل شيئاً
    if _pipeline is not None:
        return

    _check_files()

    # تحميل النموذج (Pipeline: CountVectorizer + LogisticRegression)
    with open(MODEL_PATH, "rb") as f:
        _pipeline = pickle.load(f)

    # تحميل قائمة الكلمات الفريدة
    with open(WORDS_PATH, "rb") as f:
        _words = pickle.load(f)

    # تحميل قائمة الـ tags
    with open(CLASSES_PATH, "rb") as f:
        _classes = pickle.load(f)

    # تحميل intents.json بترميز utf-8 لدعم العربية
    with open(INTENTS_PATH, "r", encoding="utf-8") as f:
        _intents = json.load(f)


# ── 6. تنظيف نص المستخدم ─────────────────────────────────────────────────────
def _clean_text(text: str) -> str:
    """
    تطبيق نفس خطوات التنظيف المستخدمة في train.py
    لضمان الاتساق بين التدريب والتنبؤ.

    الخطوات:
      - تحويل للأحرف الصغيرة
      - إزالة الرموز والأرقام (مع الحفاظ على الحروف العربية)
      - حذف المسافات الزائدة
    """
    text = text.lower()
    text = re.sub(r"[^a-zأ-ي\s]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


# ── 7. توقع الـ Intent ────────────────────────────────────────────────────────
def predict_intent(user_message: str) -> dict:
    """
    يحلل رسالة المستخدم ويعيد:
    {
        "tag"        : اسم الـ intent المتوقع,
        "confidence" : نسبة الثقة (0.0 → 1.0),
        "all_probs"  : قائمة بكل الـ tags واحتمالاتها مرتبة تنازلياً
    }
    """
    _load_all()

    cleaned = _clean_text(user_message)

    # predict_proba يعيد مصفوفة احتمالات لكل tag
    proba_array = _pipeline.predict_proba([cleaned])[0]

    # ربط كل tag باحتماله وترتيبها تنازلياً
    tag_probs = sorted(
        zip(_pipeline.classes_, proba_array),
        key=lambda x: x[1],
        reverse=True
    )

    best_tag, best_prob = tag_probs[0]

    return {
        "tag":        best_tag,
        "confidence": round(float(best_prob), 4),
        "all_probs":  [(t, round(float(p), 4)) for t, p in tag_probs]
    }


# ── 8. اختيار الرد المناسب ────────────────────────────────────────────────────
def get_response(user_message: str) -> str:
    """
    الدالة الرئيسية التي تستقبل رسالة وتعيد رداً نصياً.

    المنطق:
      1. تنظيف الرسالة
      2. توقع الـ intent والثقة
      3. لو الثقة أقل من CONFIDENCE_THRESHOLD → رد fallback
      4. البحث عن الـ intent في intents.json
      5. اختيار رد عشوائي من responses

    يعيد: رد نصي جاهز للعرض
    """
    _load_all()

    # ── حالة الرسالة الفارغة ─────────────────────────────────
    if not user_message.strip():
        return "يبدو أنك لم تكتب شيئاً! كيف يمكنني مساعدتك؟"

    # ── التوقع ───────────────────────────────────────────────
    result     = predict_intent(user_message)
    tag        = result["tag"]
    confidence = result["confidence"]

    # ── ثقة منخفضة → رد fallback ────────────────────────────
    if confidence < CONFIDENCE_THRESHOLD:
        tag = "fallback"

    # ── البحث عن الـ intent وسحب الردود ─────────────────────
    for intent in _intents["intents"]:
        if intent["tag"] == tag:
            return random.choice(intent["responses"])

    # ── إذا لم يُعثر على الـ tag نهائياً (حالة احتياطية) ────
    return "عذراً، لم أفهم ذلك تماماً. هل يمكنك إعادة الصياغة؟"


# ── 9. وضع التشخيص (Debug) ───────────────────────────────────────────────────
def get_response_debug(user_message: str) -> dict:
    """
    نفس get_response لكن تعيد تفاصيل إضافية للتطوير والاختبار.
    مفيدة عند تطوير البوت وتحسين intents.json.

    تعيد:
    {
        "response"   : الرد النصي,
        "tag"        : الـ intent المُختار,
        "confidence" : نسبة الثقة,
        "top_3"      : أعلى 3 توقعات مع احتمالاتها
    }
    """
    _load_all()

    result     = predict_intent(user_message)
    tag        = result["tag"]
    confidence = result["confidence"]
    used_tag   = tag if confidence >= CONFIDENCE_THRESHOLD else "fallback"

    response = get_response(user_message)

    return {
        "response":   response,
        "tag":        used_tag,
        "confidence": confidence,
        "top_3":      result["all_probs"][:3]
    }


# ── 10. واجهة سطر الأوامر (CLI) ──────────────────────────────────────────────
def run_cli() -> None:
    """
    تشغيل البوت مباشرة من Terminal.
    - اكتب رسالتك واضغط Enter للحصول على رد.
    - اكتب 'quit' أو 'exit' أو 'خروج' للإنهاء.
    - اكتب 'debug' قبل رسالتك لرؤية تفاصيل التوقع.
      مثال: debug أنا حزين
    """
    print("\n" + "=" * 60)
    print("   🌱 Growia AI ChatBot — وضع المحادثة")
    print("   اكتب 'quit' للخروج | 'debug <رسالة>' للتشخيص")
    print("=" * 60)

    # تحميل مبكر لتجنب التأخير في أول رسالة
    _load_all()
    print("✅ النموذج محمّل وجاهز!\n")

    while True:
        try:
            # ── استقبال المدخل ───────────────────────────────
            user_input = input("أنت  : ").strip()

            # ── أوامر الخروج ─────────────────────────────────
            if user_input.lower() in ("quit", "exit", "خروج", "q"):
                print("\nBotia : وداعاً! أتمنى أن أكون قد ساعدتك. 🌱")
                print("=" * 60)
                break

            # ── تجاهل المدخل الفارغ ──────────────────────────
            if not user_input:
                continue

            # ── وضع التشخيص (debug) ──────────────────────────
            if user_input.lower().startswith("debug "):
                message = user_input[6:].strip()
                if not message:
                    print("البوت : استخدام: debug <رسالتك>")
                    continue

                result = get_response_debug(message)
                print(f"\n┌─ DEBUG ─────────────────────────────────────")
                print(f"│  Intent    : {result['tag']}")
                print(f"│  Confidence: {result['confidence'] * 100:.1f}%")
                print(f"│  Top 3     :")
                for t, p in result["top_3"]:
                    bar = "█" * int(p * 20)
                    print(f"│    {t:<22} {p*100:5.1f}%  {bar}")
                print(f"└─────────────────────────────────────────────")
                print(f"البوت : {result['response']}\n")
                continue

            # ── الرد الطبيعي ─────────────────────────────────
            response = get_response(user_input)
            print(f"البوت : {response}\n")

        except KeyboardInterrupt:
            # Ctrl+C للخروج بأمان
            print("\n\nBotia : تم الخروج. إلى اللقاء! 🌱")
            print("=" * 60)
            break


# ── نقطة الدخول ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    run_cli()
