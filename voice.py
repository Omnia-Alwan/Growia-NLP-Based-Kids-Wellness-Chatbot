"""
╔══════════════════════════════════════════════════════════════╗
║           Growia AI ChatBot — voice.py                       ║
║  وظيفة: الإدخال الصوتي (STT) والرد الصوتي (TTS)             ║
║  STT : SpeechRecognition  ←  ميكروفون → نص                  ║
║  TTS : pyttsx3            ←  نص → كلام مسموع                ║
╚══════════════════════════════════════════════════════════════╝
"""

# ── 1. استيراد المكتبات ───────────────────────────────────────────────────────
import speech_recognition as sr   # تحويل الصوت إلى نص (STT)
import pyttsx3                    # تحويل النص إلى كلام (TTS)
import threading                  # لتشغيل TTS بدون تجميد البرنامج
import time                       # للانتظار بين المحاولات
import sys                        # للخروج عند خطأ حرج
import os                         # التحقق من متغيرات البيئة

# استيراد منطق البوت من chatbot.py
from chatbot import get_response, get_response_debug


# ── 2. ثوابت الإعداد ──────────────────────────────────────────────────────────

# ── إعدادات TTS (Text-to-Speech) ─────────────────────────────
TTS_RATE   = 160     # سرعة الكلام (كلمة/دقيقة) — الافتراضي ~200
TTS_VOLUME = 0.9     # مستوى الصوت (0.0 → 1.0)
TTS_VOICE  = "ar"    # تفضيل صوت عربي إن وُجد (يُستخدم كـ fallback)

# ── إعدادات STT (Speech-to-Text) ─────────────────────────────
STT_LANGUAGE       = "ar-EG"   # اللغة الافتراضية: عربي مصري
STT_TIMEOUT        = 6         # ثواني الانتظار قبل بدء الكلام
STT_PHRASE_LIMIT   = 15        # الحد الأقصى لطول الجملة بالثواني
STT_ENERGY         = 300       # حساسية الميكروفون (أعلى = أقل حساسية)
STT_PAUSE          = 0.8       # ثواني الصمت قبل اعتبار الجملة منتهية
STT_MAX_RETRIES    = 3         # عدد المحاولات عند فشل التعرف

# ── رسائل الحالة ─────────────────────────────────────────────
MSG_LISTENING  = "🎙️  أنا أستمع... تكلّم الآن"
MSG_PROCESSING = "⚙️  جارٍ معالجة كلامك..."
MSG_UNKNOWN    = "لم أسمعك بوضوح، هل يمكنك تكرار ما قلته؟"
MSG_TIMEOUT    = "لم أسمع أي كلام. هل أنت هناك؟"
MSG_NET_ERROR  = "يوجد مشكلة في الاتصال بخدمة التعرف على الكلام."
MSG_NO_MIC     = "لا يوجد ميكروفون متاح. تأكد من توصيله."


# ── 3. محرك TTS (Singleton) ───────────────────────────────────────────────────
_tts_engine = None          # الكائن الوحيد لمحرك الصوت
_tts_lock   = threading.Lock()   # قفل لمنع التشغيل المتزامن


def _get_tts_engine() -> pyttsx3.Engine:
    """
    إنشاء محرك pyttsx3 مرة واحدة وإعادة استخدامه.
    Singleton Pattern → توفير الذاكرة وتسريع الأداء.
    يضبط السرعة والصوت والمستوى تلقائياً.
    """
    global _tts_engine

    if _tts_engine is not None:
        return _tts_engine

    _tts_engine = pyttsx3.init()

    # ── ضبط السرعة ───────────────────────────────────────────
    _tts_engine.setProperty("rate", TTS_RATE)

    # ── ضبط مستوى الصوت ──────────────────────────────────────
    _tts_engine.setProperty("volume", TTS_VOLUME)

    # ── اختيار الصوت (Voice Selection) ───────────────────────
    # نحاول إيجاد صوت عربي، وإذا لم يُوجد نستخدم أول صوت متاح
    voices = _tts_engine.getProperty("voices")
    arabic_voice = None

    for voice in voices:
        # البحث في الاسم أو الـ ID عن "arabic" أو "ar"
        voice_id = (voice.id or "").lower()
        voice_nm = (voice.name or "").lower()
        if "arabic" in voice_id or "ar" in voice_id or \
           "arabic" in voice_nm or "ar-" in voice_nm:
            arabic_voice = voice.id
            break

    if arabic_voice:
        _tts_engine.setProperty("voice", arabic_voice)

    return _tts_engine


# ── 4. تحويل النص إلى كلام (TTS) ─────────────────────────────────────────────
def speak(text: str, blocking: bool = True) -> None:
    """
    تشغيل النص كلاماً مسموعاً عبر مكبرات الصوت.

    المعاملات:
      text     : النص المراد تشغيله
      blocking : True  → انتظر حتى ينتهي الكلام قبل المتابعة
                 False → شغّل الصوت في الخلفية وتابع البرنامج

    معالجة الأخطاء:
      - RuntimeError : إذا كان المحرك مشغولاً بالفعل
      - Exception    : أي خطأ غير متوقع → يُطبع تحذير فقط
    """
    if not text or not text.strip():
        return

    def _run():
        with _tts_lock:
            try:
                engine = _get_tts_engine()
                engine.say(text)
                engine.runAndWait()
            except RuntimeError:
                # المحرك مشغول — تجاهل وتابع
                pass
            except Exception as e:
                print(f"⚠️  TTS Error: {e}")

    if blocking:
        _run()
    else:
        # تشغيل في Thread منفصل لعدم تجميد واجهة المستخدم
        t = threading.Thread(target=_run, daemon=True)
        t.start()


# ── 5. التحقق من وجود ميكروفون ───────────────────────────────────────────────
def check_microphone() -> bool:
    """
    يتحقق من أن جهاز ميكروفون متاح على النظام.
    يعيد True إذا وُجد، False إذا لم يوجد.
    مفيد للاستدعاء قبل بدء الاستماع لتجنب أخطاء غير متوقعة.
    """
    try:
        mic_list = sr.Microphone.list_microphone_names()
        return len(mic_list) > 0
    except Exception:
        return False


# ── 6. تحويل الكلام إلى نص (STT) ─────────────────────────────────────────────
def listen(
    language: str = STT_LANGUAGE,
    timeout: int  = STT_TIMEOUT,
    retries: int  = STT_MAX_RETRIES
) -> dict:
    """
    الاستماع عبر الميكروفون وتحويل الكلام إلى نص.

    المعاملات:
      language : كود اللغة مثل "ar-EG" أو "en-US"
      timeout  : ثواني الانتظار قبل بدء الكلام
      retries  : عدد المحاولات عند فشل التعرف

    المخرج (dict):
      {
          "success" : True/False,
          "text"    : النص المُعرَّف (أو "" عند الفشل),
          "error"   : نوع الخطأ إن وُجد ("unknown"|"timeout"|"network"|"mic"),
          "message" : رسالة للمستخدم
      }

    أنواع الأخطاء المعالجة:
      UnknownValueError : الميكروفون سمع صوتاً لكن لم يفهمه
      WaitTimeoutError  : لم يُكتشف أي صوت خلال مدة timeout
      RequestError      : فشل الاتصال بـ Google Speech API
      OSError           : لا يوجد ميكروفون
    """
    # ── التحقق من الميكروفون أولاً ───────────────────────────
    if not check_microphone():
        speak(MSG_NO_MIC)
        return {
            "success": False,
            "text":    "",
            "error":   "mic",
            "message": MSG_NO_MIC
        }

    recognizer = sr.Recognizer()

    # ── ضبط حساسية الميكروفون ────────────────────────────────
    recognizer.energy_threshold        = STT_ENERGY
    recognizer.pause_threshold         = STT_PAUSE
    recognizer.dynamic_energy_threshold = True   # تكيّف تلقائي مع الضجيج

    attempt = 0

    while attempt < retries:
        attempt += 1

        try:
            with sr.Microphone() as source:

                # ── معايرة الضجيج البيئي ─────────────────────
                # duration=0.5 → نصف ثانية لقياس الضجيج المحيط
                if attempt == 1:
                    recognizer.adjust_for_ambient_noise(source, duration=0.5)

                print(f"\n{MSG_LISTENING}  (محاولة {attempt}/{retries})")

                # ── الاستماع للصوت ────────────────────────────
                # timeout      : ثواني انتظار بدء الكلام
                # phrase_time_limit : أقصى مدة للجملة الواحدة
                audio = recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=STT_PHRASE_LIMIT
                )

            # ── إرسال الصوت لـ Google Speech-to-Text ──────────
            print(MSG_PROCESSING)
            text = recognizer.recognize_google(audio, language=language)
            text = text.strip()

            print(f"📝 تم التعرف: \"{text}\"")

            return {
                "success": True,
                "text":    text,
                "error":   None,
                "message": text
            }

        # ── الصوت غير مفهوم ──────────────────────────────────
        except sr.UnknownValueError:
            print(f"⚠️  لم يُفهم الكلام (محاولة {attempt}/{retries})")
            if attempt < retries:
                speak(f"لم أفهم، المحاولة {attempt + 1} من {retries}")
                time.sleep(0.5)
            else:
                speak(MSG_UNKNOWN)
                return {
                    "success": False,
                    "text":    "",
                    "error":   "unknown",
                    "message": MSG_UNKNOWN
                }

        # ── انتهى الوقت بدون كلام ────────────────────────────
        except sr.WaitTimeoutError:
            print("⚠️  انتهى وقت الانتظار")
            speak(MSG_TIMEOUT)
            return {
                "success": False,
                "text":    "",
                "error":   "timeout",
                "message": MSG_TIMEOUT
            }

        # ── خطأ في الاتصال بـ Google API ─────────────────────
        except sr.RequestError as e:
            print(f"⚠️  Network Error: {e}")
            speak(MSG_NET_ERROR)
            return {
                "success": False,
                "text":    "",
                "error":   "network",
                "message": MSG_NET_ERROR
            }

        # ── لا يوجد ميكروفون أو خطأ في الجهاز ───────────────
        except OSError as e:
            print(f"⚠️  Microphone Error: {e}")
            speak(MSG_NO_MIC)
            return {
                "success": False,
                "text":    "",
                "error":   "mic",
                "message": MSG_NO_MIC
            }

        # ── أي خطأ غير متوقع ─────────────────────────────────
        except Exception as e:
            print(f"⚠️  Unexpected Error: {e}")
            return {
                "success": False,
                "text":    "",
                "error":   "unknown",
                "message": f"خطأ غير متوقع: {str(e)}"
            }

    # لو استنفدت كل المحاولات
    return {
        "success": False,
        "text":    "",
        "error":   "unknown",
        "message": MSG_UNKNOWN
    }


# ── 7. دورة صوتية كاملة (Listen → Understand → Speak) ────────────────────────
def voice_turn(
    language: str = STT_LANGUAGE,
    debug: bool   = False
) -> dict:
    """
    دورة محادثة صوتية متكاملة في خطوة واحدة:
      1. استمع لكلام المستخدم  (listen)
      2. حوّله إلى نص          (STT)
      3. توقّع الـ intent       (chatbot)
      4. اختر الرد المناسب     (get_response)
      5. انطقه صوتاً           (speak)

    المعاملات:
      language : لغة التعرف على الكلام
      debug    : True → يُظهر تفاصيل التوقع

    المخرج (dict):
      {
          "heard"    : ما قاله المستخدم,
          "response" : رد البوت,
          "tag"      : الـ intent المُتعرَّف عليه,
          "success"  : True/False
      }
    """
    # ── الخطوة 1 & 2: الاستماع ────────────────────────────────
    listen_result = listen(language=language)

    if not listen_result["success"]:
        # فشل الاستماع — الرد الصوتي صدر بالفعل داخل listen()
        return {
            "heard":    "",
            "response": listen_result["message"],
            "tag":      "error",
            "success":  False
        }

    user_text = listen_result["text"]

    # ── الخطوة 3 & 4: التوقع والرد ───────────────────────────
    if debug:
        result   = get_response_debug(user_text)
        response = result["response"]
        tag      = result["tag"]
        print(f"\n┌─ DEBUG ──────────────────────────────────────")
        print(f"│  Intent    : {tag}")
        print(f"│  Confidence: {result['confidence'] * 100:.1f}%")
        for t, p in result["top_3"]:
            print(f"│    {t:<22} {p*100:5.1f}%")
        print(f"└──────────────────────────────────────────────")
    else:
        response = get_response(user_text)
        tag      = "unknown"

    print(f"البوت : {response}")

    # ── الخطوة 5: النطق الصوتي ────────────────────────────────
    speak(response)

    return {
        "heard":    user_text,
        "response": response,
        "tag":      tag,
        "success":  True
    }


# ── 8. واجهة سطر الأوامر الصوتية (CLI) ───────────────────────────────────────
def run_voice_cli() -> None:
    """
    تشغيل البوت في وضع المحادثة الصوتية الكاملة من Terminal.

    الأوامر الصوتية:
      قل "خروج" أو "quit" أو "وداعاً" لإنهاء البرنامج
      قل "تبديل اللغة" للتبديل بين العربية والإنجليزية

    يمكن الخروج أيضاً بـ Ctrl+C في أي وقت.
    """
    print("\n" + "=" * 60)
    print("   🌱 Growia AI ChatBot — وضع المحادثة الصوتية")
    print("   قل 'خروج' أو اضغط Ctrl+C للإنهاء")
    print("=" * 60)

    # ── التحقق من الميكروفون عند البدء ───────────────────────
    if not check_microphone():
        print(f"\n❌ {MSG_NO_MIC}")
        print("   تأكد من توصيل الميكروفون ثم أعد التشغيل.")
        sys.exit(1)

    language = STT_LANGUAGE
    print(f"✅ الميكروفون جاهز | اللغة: {language}\n")

    # رسالة ترحيب صوتية
    speak("مرحباً! أنا جرويا. كيف يمكنني مساعدتك؟")

    # ── الكلمات التي تعني الخروج ─────────────────────────────
    exit_words = {"خروج", "quit", "exit", "وداعاً", "وداعا",
                  "إنهاء", "انهاء", "stop", "bye", "goodbye"}

    # ── كلمات تبديل اللغة ────────────────────────────────────
    lang_switch = {"تبديل اللغة", "english", "switch language", "إنجليزي"}

    while True:
        try:
            result = voice_turn(language=language)

            # ── أمر الخروج الصوتي ─────────────────────────────
            heard_lower = result["heard"].lower()

            if any(word in heard_lower for word in exit_words):
                farewell = "وداعاً! أتمنى أن أكون قد ساعدتك. إلى اللقاء!"
                print(f"\nالبوت : {farewell}")
                speak(farewell)
                print("=" * 60)
                break

            # ── تبديل اللغة ───────────────────────────────────
            if any(word in heard_lower for word in lang_switch):
                if language == "ar-EG":
                    language = "en-US"
                    msg = "تم التبديل إلى الإنجليزية. Switched to English!"
                else:
                    language = "ar-EG"
                    msg = "تم التبديل إلى العربية!"
                print(f"🔁 {msg}")
                speak(msg)

            # ── انتظار قصير بين الدورات ───────────────────────
            time.sleep(0.3)

        except KeyboardInterrupt:
            print("\n\n🛑 تم الإيقاف بواسطة المستخدم")
            speak("إلى اللقاء!")
            print("=" * 60)
            break


# ── نقطة الدخول ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    run_voice_cli()
