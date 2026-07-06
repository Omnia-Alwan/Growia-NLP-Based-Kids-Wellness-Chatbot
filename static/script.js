/* ═══════════════════════════════════════════════════════════════
   Growia AI ChatBot — script.js
   وظيفة: إدارة واجهة الدردشة (إرسال، صوت، UI)
   ═══════════════════════════════════════════════════════════════ */

"use strict";

// ── 1. مراجع العناصر ─────────────────────────────────────────────────────────
const chatWindow     = document.getElementById("chatWindow");
const userInput      = document.getElementById("userInput");
const btnSend        = document.getElementById("btnSend");
const btnVoice       = document.getElementById("btnVoice");
const btnClear       = document.getElementById("btnClear");
const btnLang        = document.getElementById("btnLang");
const typingBanner   = document.getElementById("typingBanner");
const charCount      = document.getElementById("charCount");
const voiceOverlay   = document.getElementById("voiceOverlay");
const voiceStatus    = document.getElementById("voiceStatus");
const btnCancelVoice = document.getElementById("btnCancelVoice");

// ── 2. الحالة العامة ──────────────────────────────────────────────────────────
const state = {
  lang:        "ar-EG",      // اللغة الحالية للصوت
  isBotTyping: false,        // هل البوت يكتب الآن؟
  isRecording: false,        // هل التسجيل الصوتي نشط؟
  msgCount:    0             // عدد الرسائل لتوليد timestamps
};

// ── 3. أدوات مساعدة ───────────────────────────────────────────────────────────

/** تنسيق الوقت الحالي: HH:MM */
function now() {
  return new Date().toLocaleTimeString("ar-EG", { hour: "2-digit", minute: "2-digit" });
}

/** تمرير الدردشة للأسفل بسلاسة */
function scrollDown() {
  requestAnimationFrame(() => {
    chatWindow.scrollTo({ top: chatWindow.scrollHeight, behavior: "smooth" });
  });
}

/** تفعيل/تعطيل زر الإرسال بناءً على وجود نص */
function syncSendBtn() {
  btnSend.disabled = !userInput.value.trim();
}

/** ضبط ارتفاع الـ textarea تلقائياً مع الكتابة */
function autoResizeTextarea() {
  userInput.style.height = "auto";
  userInput.style.height = Math.min(userInput.scrollHeight, 120) + "px";
}

// ── 4. بناء رسالة ─────────────────────────────────────────────────────────────

/**
 * إنشاء عنصر رسالة كامل وإضافته للشاشة.
 * @param {string} text    - نص الرسالة (يدعم HTML بسيط)
 * @param {"bot"|"user"} role
 * @param {string} [tag]   - اسم الـ intent (للرسائل البوت فقط)
 * @returns {HTMLElement}  - الـ wrapper element
 */
function appendMessage(text, role, tag = null) {
  state.msgCount++;

  const wrap   = document.createElement("div");
  wrap.className = `message ${role}`;

  const avatar = document.createElement("div");
  avatar.className = "msg-avatar";
  avatar.textContent = role === "bot" ? "🌱" : "👤";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = text;   // نسمح بـ <strong> <br> <p>

  // badge الـ intent (للبوت فقط إذا توفر)
  if (role === "bot" && tag && tag !== "unknown" && tag !== "error") {
    const badge = document.createElement("div");
    badge.className = "intent-badge";
    badge.textContent = `# ${tag}`;
    bubble.appendChild(badge);
  }

  // الوقت
  const timeEl = document.createElement("div");
  timeEl.className = "msg-time";
  timeEl.textContent = now();

  // تجميع
  if (role === "bot") {
    wrap.append(avatar, bubble);
  } else {
    wrap.append(bubble, avatar);
  }

  // إضافة للشاشة
  chatWindow.appendChild(wrap);
  chatWindow.appendChild(timeEl);
  scrollDown();

  return wrap;
}

// ── 5. مؤشر الكتابة ──────────────────────────────────────────────────────────

/** إظهار "جرويا يكتب..." */
function showTyping() {
  state.isBotTyping = true;
  typingBanner.hidden = false;

  // فقاعة متحركة مؤقتة
  const wrap   = document.createElement("div");
  wrap.id      = "typingMsg";
  wrap.className = "message bot typing";

  const avatar = document.createElement("div");
  avatar.className = "msg-avatar";
  avatar.textContent = "🌱";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = `<div class="typing-dots-inner">
    <span></span><span></span><span></span>
  </div>`;

  wrap.append(avatar, bubble);
  chatWindow.appendChild(wrap);
  scrollDown();
}

/** إخفاء مؤشر الكتابة */
function hideTyping() {
  state.isBotTyping = false;
  typingBanner.hidden = true;
  document.getElementById("typingMsg")?.remove();
}

// ── 6. إرسال الرسالة النصية ───────────────────────────────────────────────────

async function sendMessage(text) {
  const msg = (text ?? userInput.value).trim();
  if (!msg || state.isBotTyping) return;

  // عرض رسالة المستخدم
  appendMessage(escapeHtml(msg), "user");
  userInput.value = "";
  autoResizeTextarea();
  syncSendBtn();
  charCount.textContent = "0/500";

  showTyping();

  try {
    const res  = await fetch("/api/chat", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ message: msg }),
    });

    const data = await res.json();
    hideTyping();

    if (data.error) {
      appendMessage(`⚠️ ${data.error}`, "bot");
    } else {
      // تأخير بسيط يحاكي التفكير
      await delay(200);
      appendMessage(escapeHtml(data.reply), "bot", data.tag);
    }

  } catch {
    hideTyping();
    appendMessage("⚠️ تعذّر الوصول إلى الخادم. تأكد من تشغيل app.py", "bot");
  }
}

// ── 7. الإدخال الصوتي ────────────────────────────────────────────────────────

async function startVoice() {
  if (state.isRecording) return;

  state.isRecording = true;
  btnVoice.classList.add("recording");
  btnVoice.querySelector(".ico-mic").style.display  = "none";
  btnVoice.querySelector(".ico-stop").style.display = "block";

  voiceOverlay.hidden = false;
  voiceStatus.textContent = "جارٍ الاستماع...";

  try {
    const res  = await fetch("/api/voice", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ language: state.lang }),
    });

    const data = await res.json();
    voiceOverlay.hidden = true;

    if (data.error) {
      appendMessage(`🎙️ ${getVoiceErrorMsg(data.error)}`, "bot");
    } else {
      // عرض ما قاله المستخدم
      if (data.heard) appendMessage(escapeHtml(data.heard), "user");
      // عرض رد البوت
      if (data.reply) {
        await delay(300);
        appendMessage(escapeHtml(data.reply), "bot", data.tag);
      }
    }

  } catch {
    voiceOverlay.hidden = true;
    appendMessage("⚠️ خطأ في الاتصال بخدمة الصوت.", "bot");
  } finally {
    resetVoiceBtn();
  }
}

function cancelVoice() {
  voiceOverlay.hidden = true;
  resetVoiceBtn();
}

function resetVoiceBtn() {
  state.isRecording = false;
  btnVoice.classList.remove("recording");
  btnVoice.querySelector(".ico-mic").style.display  = "block";
  btnVoice.querySelector(".ico-stop").style.display = "none";
}

function getVoiceErrorMsg(errorCode) {
  const msgs = {
    unknown: "لم أفهم ما قلته. هل يمكنك التكرار؟",
    timeout: "لم أسمع أي كلام. حاول مجدداً!",
    network: "مشكلة في الاتصال بخدمة التعرف على الكلام.",
    mic:     "لا يوجد ميكروفون. تأكد من توصيله."
  };
  return msgs[errorCode] || "حدث خطأ غير متوقع.";
}

// ── 8. تبديل اللغة ───────────────────────────────────────────────────────────

function toggleLang() {
  if (state.lang === "ar-EG") {
    state.lang = "en-US";
    btnLang.title = "Switch to Arabic";
    appendMessage("🌐 تم التبديل إلى <strong>الإنجليزية</strong>. Voice is now in English.", "bot");
  } else {
    state.lang = "ar-EG";
    btnLang.title = "تبديل اللغة";
    appendMessage("🌐 تم التبديل إلى <strong>العربية</strong>.", "bot");
  }
}

// ── 9. مسح المحادثة ──────────────────────────────────────────────────────────

function clearChat() {
  // نحتفظ بعنصر الترحيب فقط
  const welcome = document.getElementById("welcomeMsg");
  chatWindow.innerHTML = "";
  if (welcome) chatWindow.appendChild(welcome);
  state.msgCount = 0;
}

// ── 10. أدوات عامة ───────────────────────────────────────────────────────────

/** تحويل النص إلى HTML آمن */
function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/\n/g, "<br>");
}

/** انتظار بالميلي ثانية */
const delay = ms => new Promise(r => setTimeout(r, ms));

// ── 11. الأحداث ───────────────────────────────────────────────────────────────

// زر الإرسال
btnSend.addEventListener("click", () => sendMessage());

// Enter للإرسال (Shift+Enter لسطر جديد)
userInput.addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

// تحديث عداد الأحرف وارتفاع الـ textarea
userInput.addEventListener("input", () => {
  syncSendBtn();
  autoResizeTextarea();
  charCount.textContent = `${userInput.value.length}/500`;
});

// زر الصوت
btnVoice.addEventListener("click", startVoice);

// إلغاء الصوت
btnCancelVoice.addEventListener("click", cancelVoice);

// مسح الدردشة
btnClear.addEventListener("click", () => {
  if (confirm("هل تريد مسح المحادثة؟")) clearChat();
});

// تبديل اللغة
btnLang.addEventListener("click", toggleLang);

// أزرار المزاج
document.querySelectorAll(".mood-btn").forEach(btn => {
  btn.addEventListener("click", () => sendMessage(btn.dataset.msg));
});

// Quick chips
chatWindow.addEventListener("click", e => {
  const chip = e.target.closest(".chip");
  if (chip) sendMessage(chip.dataset.msg);
});

// إغلاق الـ overlay بالنقر خارجه
voiceOverlay.addEventListener("click", e => {
  if (e.target === voiceOverlay) cancelVoice();
});
