"""
╔══════════════════════════════════════════════════════════════╗
║         Growia AI ChatBot — app.py (Fixed Path)              ║
║    Routes: Chat · Voice · Mood · History · Dashboards        ║
╚══════════════════════════════════════════════════════════════╝
"""
import os
import sys
from flask import Flask, render_template, request, jsonify
from chatbot      import get_response, get_response_debug
from voice        import listen, speak
from mood_tracker import (
    save_message,
    get_today_mood_summary,
    get_mood_trend,
    get_emotion_statistics,
    generate_daily_report,
    get_child_dashboard_data,
    get_parent_dashboard_data,
    get_chat_history,
    get_available_report_dates,
)

# 🛠️ تحديد مسار المجلد الأساسي للمشروع لضمان الوصول للملفات
base_dir = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, 
            template_folder=os.path.join(base_dir, 'templates'),
            static_folder=os.path.join(base_dir, 'static'))


# ══════════════════════════════════════════════════════════════
#  PAGES
# ══════════════════════════════════════════════════════════════

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/child")
def child_dashboard():
    return render_template("child_dashboard.html")

@app.route("/parent")
def parent_dashboard():
    return render_template("parent_dashboard.html")


# ══════════════════════════════════════════════════════════════
#  API — CHAT
# ══════════════════════════════════════════════════════════════

@app.route("/api/chat", methods=["POST"])
def chat():
    data    = request.get_json(force=True, silent=True) or {}
    message = data.get("message", "").strip()

    if not message:
        return jsonify({"error": "الرسالة فارغة"}), 400

    try:
        result = get_response_debug(message)
        save_message(
            user_text  = message,
            bot_reply  = result["response"],
            intent_tag = result["tag"],
            confidence = result["confidence"],
            mode       = "text"
        )
        return jsonify({
            "reply":      result["response"],
            "tag":        result["tag"],
            "confidence": result["confidence"]
        })
    except FileNotFoundError:
        return jsonify({"error": "شغّل python train.py أولاً"}), 503
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ══════════════════════════════════════════════════════════════
#  API — VOICE
# ══════════════════════════════════════════════════════════════

@app.route("/api/voice", methods=["POST"])
def voice_input():
    data     = request.get_json(force=True, silent=True) or {}
    language = data.get("language", "ar-EG")

    result = listen(language=language)
    if not result["success"]:
        return jsonify({"error": result["error"], "message": result["message"], "heard": ""}), 200

    user_text  = result["text"]
    bot_result = get_response_debug(user_text)

    save_message(
        user_text  = user_text,
        bot_reply  = bot_result["response"],
        intent_tag = bot_result["tag"],
        confidence = bot_result["confidence"],
        mode       = "voice"
    )

    speak(bot_result["response"], blocking=False)
    return jsonify({
        "heard": user_text,
        "reply": bot_result["response"],
        "tag":   bot_result["tag"]
    })


# ══════════════════════════════════════════════════════════════
#  API — MOOD & HISTORY
# ══════════════════════════════════════════════════════════════

@app.route("/api/mood/today", methods=["GET"])
def mood_today():
    return jsonify(get_today_mood_summary())

@app.route("/api/mood/trend", methods=["GET"])
def mood_trend():
    days = int(request.args.get("days", 7))
    return jsonify(get_mood_trend(days))

@app.route("/api/history", methods=["GET"])
def chat_history():
    limit = int(request.args.get("limit", 50))
    return jsonify(get_chat_history(limit))

@app.route("/api/stats", methods=["GET"])
def emotion_stats():
    days = int(request.args.get("days", 30))
    return jsonify(get_emotion_statistics(days))


# ══════════════════════════════════════════════════════════════
#  API — REPORTS
# ══════════════════════════════════════════════════════════════

@app.route("/api/report", methods=["GET"])
def daily_report():
    target = request.args.get("date")   # YYYY-MM-DD أو فارغ = اليوم
    return jsonify(generate_daily_report(target))

@app.route("/api/report/dates", methods=["GET"])
def report_dates():
    return jsonify(get_available_report_dates())


# ══════════════════════════════════════════════════════════════
#  API — DASHBOARDS
# ══════════════════════════════════════════════════════════════

@app.route("/api/dashboard/child", methods=["GET"])
def api_child_dashboard():
    return jsonify(get_child_dashboard_data())

@app.route("/api/dashboard/parent", methods=["GET"])
def api_parent_dashboard():
    return jsonify(get_parent_dashboard_data())


# ══════════════════════════════════════════════════════════════
#  HEALTH
# ══════════════════════════════════════════════════════════════

@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "bot": "Growia AI ChatBot v2"})


if __name__ == "__main__":
    # طباعة المسار للتأكد من أن السيرفر يرى الملفات
    print(f"✅ Templates path: {os.path.join(base_dir, 'templates')}")
    app.run(debug=True, host="0.0.0.0", port=5000)