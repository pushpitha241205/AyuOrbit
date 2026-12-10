const AyuAlarm = {
  audioCtx: null,
  intervalId: null,
  activeKey: null,
  dismissedKeys: new Set(),
  soundUnlocked: false,

  unlockAudio() {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return false;
    if (!this.audioCtx) {
      this.audioCtx = new Ctx();
    }
    if (this.audioCtx.state === "suspended") {
      this.audioCtx.resume().catch(() => null);
    }
    this.soundUnlocked = true;
    document.querySelectorAll("[data-alarm-enable-btn]").forEach((b) => {
      b.textContent = "Alarm Sound: ON";
      b.classList.remove("btn-outline-warning");
      b.classList.add("btn-success");
    });
    if ("Notification" in window && Notification.permission === "default") {
      Notification.requestPermission().catch(() => null);
    }
    return true;
  },

  playChime(isUrgent = false) {
    try {
      this.unlockAudio();
      if (!this.audioCtx) return;
      const now = this.audioCtx.currentTime;
      const freqs = isUrgent ? [980, 740, 980] : [880, 660];
      freqs.forEach((f, idx) => {
        const osc = this.audioCtx.createOscillator();
        const gain = this.audioCtx.createGain();
        osc.type = isUrgent ? "square" : "sine";
        osc.frequency.setValueAtTime(f, now + idx * 0.22);
        gain.gain.setValueAtTime(0.001, now + idx * 0.22);
        gain.gain.exponentialRampToValueAtTime(isUrgent ? 0.22 : 0.3, now + idx * 0.22 + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.22 + 0.2);
        osc.connect(gain);
        gain.connect(this.audioCtx.destination);
        osc.start(now + idx * 0.22);
        osc.stop(now + idx * 0.22 + 0.21);
      });
    } catch {
      // Browser blocked autoplay before user gesture
    }
  },

  trigger({ key, title, body, imageUrl = null, urgent = false, speakLang = null, primaryLabel = "OK", onPrimary = null, secondaryLabel = null, onSecondary = null }) {
    if (this.dismissedKeys.has(key) || this.activeKey === key) return;
    this.stop(false);
    this.activeKey = key;

    this.playChime(urgent);
    this.intervalId = setInterval(() => this.playChime(urgent), 2800);

    if (speakLang && "speechSynthesis" in window) {
      try {
        const utter = new SpeechSynthesisUtterance(`${title}. ${body}`);
        utter.lang = speakLang === "te" ? "te-IN" : speakLang === "hi" ? "hi-IN" : "en-US";
        window.speechSynthesis.cancel();
        window.speechSynthesis.speak(utter);
      } catch {
        // Ignore speech synthesis errors
      }
    }

    if ("Notification" in window && Notification.permission === "granted") {
      try {
        new Notification(title, { body, icon: "/assets/img/icon-192.png" });
      } catch {
        // Ignore if mobile browser requires SW notification
      }
    }

    let overlay = document.getElementById("ayuLiveAlarmOverlay");
    if (!overlay) {
      overlay = document.createElement("div");
      overlay.id = "ayuLiveAlarmOverlay";
      overlay.style.cssText =
        "position:fixed;inset:0;z-index:2500;background:rgba(15,23,42,0.72);display:flex;align-items:center;justify-content:center;padding:1rem;";
      document.body.appendChild(overlay);
    }
    overlay.innerHTML = "";
    overlay.style.display = "flex";

    const card = document.createElement("div");
    card.className = `card-ayu p-4 bg-white text-center border-3 ${urgent ? "border-danger" : "border-success"}`;
    card.style.maxWidth = "460px";
    card.style.width = "100%";

    const badge = document.createElement("div");
    badge.className = `badge ${urgent ? "text-bg-danger" : "text-bg-warning"} fs-6 px-3 py-2 mb-3`;
    badge.textContent = urgent ? "URGENT GUARDIAN ALARM" : "MEDICINE REMINDER ALARM";
    card.appendChild(badge);

    if (imageUrl) {
      const img = document.createElement("img");
      img.src = imageUrl;
      img.alt = title;
      img.className = "d-block mx-auto mb-3 rounded-3 border";
      img.style.width = "110px";
      img.style.height = "110px";
      img.style.objectFit = "cover";
      card.appendChild(img);
    }

    const h = document.createElement("h3");
    h.className = "h4 fw-bold mb-2";
    h.textContent = title;

    const p = document.createElement("p");
    p.className = "text-secondary mb-4";
    p.textContent = body;

    const pBtn = document.createElement("button");
    pBtn.type = "button";
    pBtn.className = `btn ${urgent ? "btn-danger" : "btn-success"} btn-lg w-100 fw-bold mb-2`;
    pBtn.textContent = primaryLabel;
    pBtn.addEventListener("click", async () => {
      this.dismissedKeys.add(key);
      this.stop(true);
      if (typeof onPrimary === "function") await onPrimary();
    });

    card.append(h, p, pBtn);

    if (secondaryLabel) {
      const sBtn = document.createElement("button");
      sBtn.type = "button";
      sBtn.className = "btn btn-outline-secondary w-100";
      sBtn.textContent = secondaryLabel;
      sBtn.addEventListener("click", async () => {
        this.dismissedKeys.add(key);
        this.stop(true);
        if (typeof onSecondary === "function") await onSecondary();
      });
      card.appendChild(sBtn);
    }

    overlay.appendChild(card);
  },

  stop(hideOverlay = true) {
    if (this.intervalId) {
      clearInterval(this.intervalId);
      this.intervalId = null;
    }
    this.activeKey = null;
    if (hideOverlay) {
      const overlay = document.getElementById("ayuLiveAlarmOverlay");
      if (overlay) overlay.style.display = "none";
    }
  },
};

window.AyuAlarm = AyuAlarm;
document.addEventListener("DOMContentLoaded", () => {
  document.body.addEventListener("pointerdown", () => {
    if (!AyuAlarm.soundUnlocked) AyuAlarm.unlockAudio();
  }, { once: true });
});
