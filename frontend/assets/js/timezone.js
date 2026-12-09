const AyuTimezone = {
  formatInZone(dateInput, timeZone, locale = "en-IN") {
    const dt = dateInput instanceof Date ? dateInput : new Date(dateInput);
    return new Intl.DateTimeFormat(locale, {
      timeZone,
      year: "numeric",
      month: "short",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: true,
      timeZoneName: "short",
    }).format(dt);
  },

  startDualClock(elderlyEl, familyEl, elderlyTz = "Asia/Kolkata", familyTz = "America/New_York") {
    const update = () => {
      const now = new Date();
      if (elderlyEl) elderlyEl.textContent = this.formatInZone(now, elderlyTz, "en-IN");
      if (familyEl) familyEl.textContent = this.formatInZone(now, familyTz, "en-US");
    };
    update();
    return setInterval(update, 1000);
  },
};

window.AyuTimezone = AyuTimezone;
