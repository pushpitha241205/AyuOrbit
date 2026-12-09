const AyuWallpaper = {
  THEMES: ["serenity", "sunrise", "ocean", "clean"],

  getCurrent() {
    const saved = localStorage.getItem("ayu_wallpaper");
    return this.THEMES.includes(saved) ? saved : "serenity";
  },

  apply(themeName) {
    const chosen = this.THEMES.includes(themeName) ? themeName : "serenity";
    localStorage.setItem("ayu_wallpaper", chosen);
    this.THEMES.forEach((t) => document.body.classList.remove(`wallpaper-${t}`));
    document.body.classList.add(`wallpaper-${chosen}`);
    document.querySelectorAll("[data-wallpaper-switcher]").forEach((el) => {
      el.value = chosen;
    });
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
