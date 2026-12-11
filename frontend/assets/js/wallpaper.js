const AyuWallpaper = {
  THEMES: ["snow", "serenity", "sunrise", "ocean", "clean"],
  snowAnimId: null,

  getCurrent() {
    const saved = localStorage.getItem("ayu_wallpaper");
    return this.THEMES.includes(saved) ? saved : "snow";
  },

  startSnowfall() {
    let canvas = document.getElementById("ayuSnowCanvas");
    if (!canvas) {
      canvas = document.createElement("canvas");
      canvas.id = "ayuSnowCanvas";
      document.body.prepend(canvas);
    }
    canvas.style.display = "block";
    if (this.snowAnimId) return;

    const ctx = canvas.getContext("2d");
    const resize = () => {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    };
    resize();
    window.addEventListener("resize", resize);

    const flakes = Array.from({ length: 55 }, () => ({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      r: 1.8 + Math.random() * 3.5,
      vy: 0.6 + Math.random() * 1.4,
      vx: -0.35 + Math.random() * 0.7,
      alpha: 0.45 + Math.random() * 0.45,
    }));

    const tick = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      for (const f of flakes) {
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(255, 255, 255, ${f.alpha})`;
        ctx.fill();
        f.y += f.vy;
        f.x += f.vx;
        if (f.y > canvas.height + 6) {
          f.y = -6;
          f.x = Math.random() * canvas.width;
        }
        if (f.x < -6) f.x = canvas.width + 6;
        if (f.x > canvas.width + 6) f.x = -6;
      }
      this.snowAnimId = requestAnimationFrame(tick);
    };
    this.snowAnimId = requestAnimationFrame(tick);
  },

  stopSnowfall() {
    if (this.snowAnimId) {
      cancelAnimationFrame(this.snowAnimId);
      this.snowAnimId = null;
    }
    const canvas = document.getElementById("ayuSnowCanvas");
    if (canvas) canvas.style.display = "none";
  },

  apply(themeName) {
    const chosen = this.THEMES.includes(themeName) ? themeName : "snow";
    localStorage.setItem("ayu_wallpaper", chosen);
    this.THEMES.forEach((t) => document.body.classList.remove(`wallpaper-${t}`));
    document.body.classList.add(`wallpaper-${chosen}`);
    document.querySelectorAll("[data-wallpaper-switcher]").forEach((el) => {
      el.value = chosen;
    });
    if (chosen === "snow") {
      this.startSnowfall();
    } else {
      this.stopSnowfall();
    }
  },

  init() {
    this.apply(this.getCurrent());
    document.querySelectorAll("[data-wallpaper-switcher]").forEach((el) => {
      el.value = this.getCurrent();
      el.addEventListener("change", (e) => this.apply(e.target.value));
    });
  },
};

window.AyuWallpaper = AyuWallpaper;
document.addEventListener("DOMContentLoaded", () => AyuWallpaper.init());
