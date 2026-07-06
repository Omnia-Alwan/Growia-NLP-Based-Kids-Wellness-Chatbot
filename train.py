import json
import pickle
import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer # التعديل 1: أفضل من CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score

# ── 2. ثوابت المشروع ──────────────────────────────────────────────────────────
INTENTS_PATH = "intents.json"
MODEL_PATH   = "model.pkl"
WORDS_PATH   = "words.pkl"
CLASSES_PATH = "classes.pkl"

# ── 3. تنظيف النص (Preprocessing) المعدل للعربي ────────────────────────────
def clean_text(text: str) -> str:
    text = text.lower()
    
    # تحسين التعامل مع الحروف العربية (Normalization)
    text = re.sub("[إأآا]", "ا", text)
    text = re.sub("ى", "ي", text)
    text = re.sub("ؤ", "ء", text)
    text = re.sub("ئ", "ء", text)
    text = re.sub("ة", "ه", text)
    text = re.sub(r'(.)\1+', r'\1', text) # إزالة التكرار (هااااي -> هاي)

    # إزالة الرموز والحفاظ على الحروف العربية والإنجليزية
    text = re.sub(r"[^a-z\u0600-\u06FF\s]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

# ── 4. قراءة وتحليل intents.json ──────────────────────────────────────────────
def load_intents(path: str) -> dict:
    print(f"📂 قراءة الملف: {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    print(f"   ✅ تم تحميل {len(data['intents'])} intent بنجاح")
    return data

# ── 5. تجهيز بيانات التدريب ───────────────────────────────────────────────────
def prepare_data(intents: dict):
    X = []
    y = []
    words = []
    classes = []

    for intent in intents["intents"]:
        tag = intent["tag"]
        if tag not in classes:
            classes.append(tag)

        for pattern in intent["patterns"]:
            cleaned = clean_text(pattern)
            X.append(cleaned)
            y.append(tag)
            for word in cleaned.split():
                if word not in words:
                    words.append(word)

    classes.sort()
    words.sort()

    print(f"\n📊 إحصائيات البيانات:")
    print(f"   • عدد الجمل (patterns) : {len(X)}")
    print(f"   • عدد الـ intents       : {len(classes)}")
    print(f"   • عدد الكلمات الفريدة  : {len(words)}")
    return X, y, words, classes

# ── 6. بناء النموذج (Pipeline المحسن) ───────────────────────────────────────────
def build_model() -> Pipeline:
    pipeline = Pipeline([
        ("vectorizer", TfidfVectorizer(
            ngram_range=(1, 2),      # كلمات فردية وثنائية
            min_df=1,                
            stop_words=None          # لا نحذف كلمات في البوتات الصغيرة
        )),
        ("classifier", LogisticRegression(
            C=20,                    # زيادة القوة للتعامل مع عينات قليلة
            max_iter=1000,
            multi_class="multinomial",
            solver="lbfgs",
            random_state=42
        ))
    ])
    return pipeline

# ── 7. تقييم النموذج ──────────────────────────────────────────────────────────
def evaluate_model(pipeline: Pipeline, X_test: list, y_test: list) -> None:
    y_pred    = pipeline.predict(X_test)
    accuracy  = accuracy_score(y_test, y_pred)
    report    = classification_report(y_test, y_pred, zero_division=0)

    print(f"\n📈 نتائج التقييم المحسنة:")
    print(f"   • الدقة الكلية (Accuracy) : {accuracy * 100:.2f}%")
    print("\n" + "─" * 60)
    print(report)
    print("─" * 60)

# ── 8. حفظ الملفات ───────────────────────────────────────────────────────────
def save_artifacts(pipeline: Pipeline, words: list, classes: list) -> None:
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(pipeline, f)
    print(f"   💾 model.pkl   → تم الحفظ")
    with open(WORDS_PATH, "wb") as f:
        pickle.dump(words, f)
    print(f"   💾 words.pkl   → تم الحفظ")
    with open(CLASSES_PATH, "wb") as f:
        pickle.dump(classes, f)
    print(f"   💾 classes.pkl → تم الحفظ")

# ── 9. الدالة الرئيسية ────────────────────────────────────────────────────────
def train():
    print("=" * 60)
    print("   🌱 Growia AI ChatBot — بدء عملية التدريب المطورة")
    print("=" * 60)

    intents = load_intents(INTENTS_PATH)
    X, y, words, classes = prepare_data(intents)

    # تقسيم البيانات مع التأكد من وجود عينات كافية
    X_train, X_test, y_train, y_test = train_test_split(
        X, y,
        test_size=0.15,      # تقليل حجم الاختبار قليلاً لزيادة بيانات التدريب
        stratify=y,
        random_state=42
    )

    print(f"\n✂️ تقسيم البيانات: ({len(X_train)} تدريب، {len(X_test)} اختبار)")
    
    print("\n🔧 بناء النموذج (Tfidf + LogisticRegression)...")
    pipeline = build_model()

    print("⚙️ جارٍ التدريب...")
    pipeline.fit(X_train, y_train)
    print("   ✅ انتهى التدريب!")

    evaluate_model(pipeline, X_test, y_test)
    
    print("\n💾 حفظ الملفات:")
    save_artifacts(pipeline, words, classes)

    print("\n" + "=" * 60)
    print("   🎉 مبروك يا نوران! التدريب انتهى")
    print("   تقدري تشغلي app.py دلوقتي")
    print("=" * 60)

if __name__ == "__main__":
    train()