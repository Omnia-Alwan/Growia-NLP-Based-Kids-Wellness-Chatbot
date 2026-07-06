"""
╔══════════════════════════════════════════════════════════════╗
║         Growia AI ChatBot — mood_tracker.py                  ║
║  وظيفة: تتبع المزاج، حفظ التاريخ، إنتاج إحصائيات           ║
║  التخزين: JSON محلي في مجلد data/                           ║
╚══════════════════════════════════════════════════════════════╝
"""

import json
import os
from datetime import datetime, date, timedelta
from collections import Counter, defaultdict
from typing import Optional


# ── المسارات ──────────────────────────────────────────────────────────────────
DATA_DIR       = "data"
HISTORY_FILE   = os.path.join(DATA_DIR, "chat_history.json")
MOOD_FILE      = os.path.join(DATA_DIR, "mood_log.json")
REPORT_FILE    = os.path.join(DATA_DIR, "daily_reports.json")

os.makedirs(DATA_DIR, exist_ok=True)


# ── خريطة الـ Intent إلى مشاعر ────────────────────────────────────────────────
INTENT_EMOTION_MAP = {
    "sadness":          {"emotion": "حزن",    "emoji": "😢", "color": "#3b82f6", "valence": -2},
    "happiness":        {"emotion": "سعادة",  "emoji": "😄", "color": "#22c55e", "valence":  2},
    "anxiety":          {"emotion": "قلق",    "emoji": "😰", "color": "#f59e0b", "valence": -1},
    "anger":            {"emotion": "غضب",    "emoji": "😠", "color": "#ef4444", "valence": -2},
    "stress":           {"emotion": "توتر",   "emoji": "😤", "color": "#f97316", "valence": -1},
    "motivation":       {"emotion": "تحفيز",  "emoji": "💪", "color": "#8b5cf6", "valence":  1},
    "emotional_support":{"emotion": "حاجة دعم","emoji":"🤗", "color": "#06b6d4", "valence":  0},
    "bullying":         {"emotion": "أذى",    "emoji": "😔", "color": "#dc2626", "valence": -3},
    "greeting":         {"emotion": "ترحيب",  "emoji": "👋", "color": "#10b981", "valence":  1},
    "goodbye":          {"emotion": "وداع",   "emoji": "👋", "color": "#6b7280", "valence":  0},
    "study":            {"emotion": "دراسة",  "emoji": "📚", "color": "#0ea5e9", "valence":  0},
    "sleep":            {"emotion": "نوم",    "emoji": "😴", "color": "#7c3aed", "valence":  0},
    "sports":           {"emotion": "نشاط",   "emoji": "⚽", "color": "#16a34a", "valence":  1},
    "food":             {"emotion": "غذاء",   "emoji": "🍎", "color": "#d97706", "valence":  0},
    "parent_questions": {"emotion": "أسرة",   "emoji": "👨‍👩‍👧", "color": "#0891b2", "valence":  0},
    "fallback":         {"emotion": "غير محدد","emoji": "🤔","color": "#9ca3af", "valence":  0},
}


# ── أدوات I/O ─────────────────────────────────────────────────────────────────
def _load_json(path: str, default) -> any:
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return default


def _save_json(path: str, data: any) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ══════════════════════════════════════════════════════════════
#  1. سجل المحادثات  (Chat History)
# ══════════════════════════════════════════════════════════════

def save_message(
    user_text: str,
    bot_reply: str,
    intent_tag: str,
    confidence: float,
    mode: str = "text"          # "text" | "voice"
) -> dict:
    """
    يحفظ رسالة واحدة في سجل المحادثات مع كل بياناتها.
    يعيد السجل المحفوظ.
    """
    history = _load_json(HISTORY_FILE, [])

    emotion_info = INTENT_EMOTION_MAP.get(intent_tag, INTENT_EMOTION_MAP["fallback"])

    record = {
        "id":         len(history) + 1,
        "timestamp":  datetime.now().isoformat(),
        "date":       date.today().isoformat(),
        "user_text":  user_text,
        "bot_reply":  bot_reply,
        "intent":     intent_tag,
        "emotion":    emotion_info["emotion"],
        "emoji":      emotion_info["emoji"],
        "valence":    emotion_info["valence"],
        "confidence": round(confidence, 3),
        "mode":       mode
    }

    history.append(record)
    _save_json(HISTORY_FILE, history)

    # تحديث سجل المزاج
    _update_mood_log(record)

    return record


# ══════════════════════════════════════════════════════════════
#  2. تتبع المزاج  (Mood Log)
# ══════════════════════════════════════════════════════════════

def _update_mood_log(record: dict) -> None:
    """
    يضيف إدخالاً في سجل المزاج اليومي.
    كل يوم له قائمة بمشاعر المستخدم خلاله.
    """
    mood_log = _load_json(MOOD_FILE, {})
    today    = record["date"]

    if today not in mood_log:
        mood_log[today] = []

    mood_log[today].append({
        "time":    record["timestamp"],
        "intent":  record["intent"],
        "emotion": record["emotion"],
        "emoji":   record["emoji"],
        "valence": record["valence"]
    })

    _save_json(MOOD_FILE, mood_log)


def get_today_mood_summary() -> dict:
    """
    يعيد ملخص مزاج اليوم:
    - المشاعر الأكثر تكراراً
    - المتوسط العاطفي (valence)
    - الحالة العامة
    """
    mood_log = _load_json(MOOD_FILE, {})
    today    = date.today().isoformat()
    entries  = mood_log.get(today, [])

    if not entries:
        return {
            "has_data":   False,
            "message":    "لا توجد بيانات لليوم بعد.",
            "dominant":   None,
            "valence_avg":0,
            "entries":    0
        }

    emotions  = [e["emotion"] for e in entries]
    valences  = [e["valence"] for e in entries]
    dominant  = Counter(emotions).most_common(1)[0]
    val_avg   = round(sum(valences) / len(valences), 2)

    if   val_avg >=  1.5: mood_state = "😄 ممتاز"
    elif val_avg >=  0.5: mood_state = "🙂 جيد"
    elif val_avg >= -0.5: mood_state = "😐 محايد"
    elif val_avg >= -1.5: mood_state = "😕 صعب"
    else:                 mood_state = "😢 صعب جداً"

    return {
        "has_data":    True,
        "dominant_emotion": dominant[0],
        "dominant_count":   dominant[1],
        "valence_avg": val_avg,
        "mood_state":  mood_state,
        "entries":     len(entries),
        "all_emotions": Counter(emotions)
    }


def get_mood_trend(days: int = 7) -> list:
    """
    يعيد اتجاه المزاج لآخر N يوماً.
    كل عنصر: { date, valence_avg, dominant_emotion, entries }
    """
    mood_log = _load_json(MOOD_FILE, {})
    trend    = []

    for i in range(days - 1, -1, -1):
        d       = (date.today() - timedelta(days=i)).isoformat()
        entries = mood_log.get(d, [])

        if entries:
            valences = [e["valence"] for e in entries]
            emotions = [e["emotion"] for e in entries]
            dominant = Counter(emotions).most_common(1)[0][0]
            val_avg  = round(sum(valences) / len(valences), 2)
        else:
            dominant = "-"
            val_avg  = None

        trend.append({
            "date":             d,
            "valence_avg":      val_avg,
            "dominant_emotion": dominant,
            "entries":          len(entries)
        })

    return trend


# ══════════════════════════════════════════════════════════════
#  3. الإحصائيات  (Statistics)
# ══════════════════════════════════════════════════════════════

def get_emotion_statistics(days: int = 30) -> dict:
    """
    يعيد إحصائيات المشاعر لآخر N يوماً:
    - توزيع المشاعر (%)
    - الـ intent الأكثر تكراراً
    - أكثر الأيام نشاطاً
    - إجمالي الرسائل
    """
    history = _load_json(HISTORY_FILE, [])

    cutoff = (date.today() - timedelta(days=days)).isoformat()
    recent = [r for r in history if r.get("date", "") >= cutoff]

    if not recent:
        return {"has_data": False, "total": 0}

    intents  = [r["intent"]  for r in recent]
    emotions = [r["emotion"] for r in recent]
    dates    = [r["date"]    for r in recent]

    intent_counts  = Counter(intents)
    emotion_counts = Counter(emotions)
    date_counts    = Counter(dates)

    total = len(recent)

    emotion_dist = [
        {
            "emotion": e,
            "count":   c,
            "percent": round(c / total * 100, 1),
            "color":   next(
                (v["color"] for v in INTENT_EMOTION_MAP.values() if v["emotion"] == e),
                "#9ca3af"
            ),
            "emoji": next(
                (v["emoji"] for v in INTENT_EMOTION_MAP.values() if v["emotion"] == e),
                "❓"
            )
        }
        for e, c in emotion_counts.most_common()
    ]

    top_days = [
        {"date": d, "count": c}
        for d, c in date_counts.most_common(5)
    ]

    return {
        "has_data":       True,
        "total":          total,
        "period_days":    days,
        "emotion_dist":   emotion_dist,
        "top_intents":    intent_counts.most_common(5),
        "top_days":       top_days,
        "avg_per_day":    round(total / max(days, 1), 1),
        "positive_pct":   round(
            sum(1 for r in recent if r.get("valence", 0) > 0) / total * 100, 1
        ),
        "negative_pct":   round(
            sum(1 for r in recent if r.get("valence", 0) < 0) / total * 100, 1
        ),
    }


# ══════════════════════════════════════════════════════════════
#  4. التقرير اليومي  (Daily Report)
# ══════════════════════════════════════════════════════════════

def generate_daily_report(target_date: Optional[str] = None) -> dict:
    """
    يولّد تقريراً يومياً شاملاً.
    target_date: YYYY-MM-DD (افتراضي: اليوم)
    """
    target = target_date or date.today().isoformat()
    history = _load_json(HISTORY_FILE, [])

    day_records = [r for r in history if r.get("date") == target]

    if not day_records:
        return {
            "date":     target,
            "has_data": False,
            "message":  f"لا توجد محادثات بتاريخ {target}"
        }

    emotions  = [r["emotion"] for r in day_records]
    intents   = [r["intent"]  for r in day_records]
    valences  = [r.get("valence", 0) for r in day_records]
    total     = len(day_records)
    val_avg   = round(sum(valences) / total, 2)

    # تحليل الوقت
    hours = [datetime.fromisoformat(r["timestamp"]).hour for r in day_records]
    peak_hour = Counter(hours).most_common(1)[0][0] if hours else 0

    # توصيات
    recommendations = _generate_recommendations(Counter(intents))

    report = {
        "date":              target,
        "has_data":          True,
        "total_messages":    total,
        "valence_avg":       val_avg,
        "dominant_emotion":  Counter(emotions).most_common(1)[0][0],
        "emotion_breakdown": dict(Counter(emotions)),
        "intent_breakdown":  dict(Counter(intents)),
        "peak_hour":         peak_hour,
        "positive_msgs":     sum(1 for v in valences if v > 0),
        "negative_msgs":     sum(1 for v in valences if v < 0),
        "neutral_msgs":      sum(1 for v in valences if v == 0),
        "recommendations":   recommendations,
        "voice_sessions":    sum(1 for r in day_records if r.get("mode") == "voice"),
        "text_sessions":     sum(1 for r in day_records if r.get("mode") == "text"),
    }

    # حفظ التقرير
    reports = _load_json(REPORT_FILE, {})
    reports[target] = report
    _save_json(REPORT_FILE, reports)

    return report


def _generate_recommendations(intent_counts: Counter) -> list:
    """يولّد توصيات مخصصة بناءً على المشاعر السائدة."""
    recs = []

    if intent_counts.get("bullying", 0) > 0:
        recs.append({
            "priority": "high",
            "icon":     "🚨",
            "text":     "الطفل أشار لموقف تنمر — يُنصح بالتحدث معه مباشرة"
        })

    if intent_counts.get("sadness", 0) >= 3:
        recs.append({
            "priority": "high",
            "icon":     "💙",
            "text":     "الطفل يشعر بحزن متكرر — خصص وقتاً للتحدث معه"
        })

    if intent_counts.get("anxiety", 0) >= 2:
        recs.append({
            "priority": "medium",
            "icon":     "🌿",
            "text":     "ظهر قلق متكرر — تمارين التنفس والراحة قد تساعد"
        })

    if intent_counts.get("study", 0) >= 3:
        recs.append({
            "priority": "medium",
            "icon":     "📚",
            "text":     "الطفل يستفسر كثيراً عن الدراسة — قد يحتاج مساعدة إضافية"
        })

    if intent_counts.get("happiness", 0) >= 2:
        recs.append({
            "priority": "low",
            "icon":     "🌟",
            "text":     "يوم مليء بالإيجابية! استمر في دعم هذه الطاقة"
        })

    if not recs:
        recs.append({
            "priority": "low",
            "icon":     "✅",
            "text":     "كل شيء يبدو طبيعياً اليوم"
        })

    return recs


# ══════════════════════════════════════════════════════════════
#  5. بيانات لوحات التحكم
# ══════════════════════════════════════════════════════════════

def get_child_dashboard_data() -> dict:
    """بيانات لوحة تحكم الطفل: مزاج اليوم + نشاط أسبوعي."""
    return {
        "today_summary": get_today_mood_summary(),
        "weekly_trend":  get_mood_trend(7),
        "total_chats":   len(_load_json(HISTORY_FILE, [])),
        "streak_days":   _calculate_streak(),
    }


def get_parent_dashboard_data() -> dict:
    """بيانات لوحة تحكم الأهل: إحصائيات + تقرير اليوم + اتجاه أسبوعي."""
    return {
        "today_report":  generate_daily_report(),
        "statistics":    get_emotion_statistics(30),
        "weekly_trend":  get_mood_trend(7),
        "recent_history":_load_json(HISTORY_FILE, [])[-20:],   # آخر 20 رسالة
    }


def _calculate_streak() -> int:
    """يحسب عدد الأيام المتتالية التي استخدم فيها الطفل البوت."""
    mood_log = _load_json(MOOD_FILE, {})
    streak   = 0
    d        = date.today()

    while True:
        if d.isoformat() in mood_log:
            streak += 1
            d -= timedelta(days=1)
        else:
            break

    return streak


def get_chat_history(limit: int = 50) -> list:
    """يعيد آخر N رسالة من السجل."""
    history = _load_json(HISTORY_FILE, [])
    return history[-limit:]


def get_available_report_dates() -> list:
    """يعيد قائمة التواريخ التي فيها تقارير."""
    reports = _load_json(REPORT_FILE, {})
    return sorted(reports.keys(), reverse=True)
