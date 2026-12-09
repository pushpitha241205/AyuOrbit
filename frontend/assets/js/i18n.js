const AyuI18n = {
  dict: {},
  currentLang: localStorage.getItem("ayu_lang") || "en",

  async load(lang) {
    const target = ["en", "te", "hi"].includes(lang) ? lang : "en";
    this.currentLang = target;
    localStorage.setItem("ayu_lang", target);
    try {
      const res = await fetch(`/assets/i18n/${target}.json`);
      this.dict = await res.json();
    } catch {
      const fallback = await fetch("/assets/i18n/en.json");
      this.dict = await fallback.json();
    }
    this.apply();
    document.documentElement.lang = target;
    document.querySelectorAll("[data-lang-switcher]").forEach((el) => {
      el.value = target;
    });
  },

  t(key, fallback = "") {
    return this.dict[key] || fallback || key;
  },

  apply() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (this.dict[key]) {
        el.textContent = this.dict[key];
      }
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-i18n-placeholder");
      if (this.dict[key]) {
        el.setAttribute("placeholder", this.dict[key]);
      }
    });
  },

  bindSwitchers(onChangeCallback = null) {
    document.querySelectorAll("[data-lang-switcher]").forEach((select) => {
      select.value = this.currentLang;
      select.addEventListener("change", async (e) => {
        const newLang = e.target.value;
        await this.load(newLang);
        if (typeof onChangeCallback === "function") {
          onChangeCallback(newLang);
        }
      });
    });
  },
};

window.AyuI18n = AyuI18n;
