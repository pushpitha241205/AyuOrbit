async function initRoleDashboard({ allowedRoles, onReady }) {
  const user = await window.AyuAuth.requireSession(allowedRoles);
  if (!user) return;

  await window.AyuI18n.load(user.preferred_language || window.AyuI18n.currentLang);
  window.AyuI18n.bindSwitchers(async (newLang) => {
    try {
      const updated = await window.AyuAPI.request("/auth/me/preferences", {
        method: "PATCH",
        body: JSON.stringify({ preferred_language: newLang }),
      });
      localStorage.setItem("ayu_user", JSON.stringify(updated));
      const langSelect = document.getElementById("prefLanguage");
      if (langSelect) langSelect.value = newLang;
    } catch {
      // Ignore if offline
    }
  });

  const nameEl = document.getElementById("userFullName");
  const roleEl = document.getElementById("userRoleBadge");
  const contactEl = document.getElementById("userContactInfo");
  const localClockEl = document.getElementById("userLocalClock");
  const utcClockEl = document.getElementById("utcClock");

  if (nameEl) nameEl.textContent = user.full_name;
  if (roleEl) roleEl.textContent = user.role_display_name;
  if (contactEl) {
    contactEl.textContent = `${user.email} | ${user.phone_country_code} ${user.phone_number} | ${user.timezone}`;
  }

  const updateClocks = () => {
    const now = new Date();
    if (localClockEl) {
      localClockEl.textContent = window.AyuTimezone.formatInZone(now, user.timezone, "en-US");
    }
    if (utcClockEl) {
      utcClockEl.textContent = now.toISOString().replace("T", " ").slice(0, 19) + " UTC";
    }
  };
  updateClocks();
  setInterval(updateClocks, 1000);

  const logoutBtn = document.getElementById("logoutBtn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", () => window.AyuAuth.logout());
  }

  // Show login email delivery status banner if returned on sign-in
  const loginEmailStatus = sessionStorage.getItem("ayu_login_email_status");
  if (loginEmailStatus) {
    sessionStorage.removeItem("ayu_login_email_status");
    const mainEl = document.querySelector("main");
    if (mainEl) {
      const banner = document.createElement("div");
      if (loginEmailStatus === "sent") {
        banner.className = "alert alert-success alert-dismissible fade show small";
        banner.textContent = `Security login email sent to ${user.email}.`;
      } else if (loginEmailStatus === "skipped_unconfigured") {
        banner.className = "alert alert-info alert-dismissible fade show small";
        banner.textContent = `Login recorded (${user.email}). To receive real inbox emails, set SMTP_HOST, SMTP_USERNAME, and SMTP_PASSWORD in .env.`;
      } else {
        banner.className = "alert alert-warning alert-dismissible fade show small";
        banner.textContent = `Login recorded. Email delivery status: ${loginEmailStatus}`;
      }
      mainEl.prepend(banner);
    }
  }

  const prefForm = document.getElementById("preferencesForm");
  if (prefForm) {
    document.getElementById("prefLanguage").value = user.preferred_language;
    document.getElementById("prefTimezone").value = user.timezone;
    document.getElementById("prefDateFormat").value = user.date_format;
    document.getElementById("prefCurrency").value = user.currency_code;

    prefForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const alertEl = document.getElementById("prefAlert");
      alertEl.className = "alert d-none";
      try {
        const updated = await window.AyuAPI.request("/auth/me/preferences", {
          method: "PATCH",
          body: JSON.stringify({
            preferred_language: document.getElementById("prefLanguage").value,
            timezone: document.getElementById("prefTimezone").value,
            date_format: document.getElementById("prefDateFormat").value,
            currency_code: document.getElementById("prefCurrency").value,
          }),
        });
        localStorage.setItem("ayu_user", JSON.stringify(updated));
        await window.AyuI18n.load(updated.preferred_language);
        if (contactEl) {
          contactEl.textContent = `${updated.email} | ${updated.phone_country_code} ${updated.phone_number} | ${updated.timezone}`;
        }
        alertEl.textContent = "Preferences updated successfully.";
        alertEl.className = "alert alert-success";
      } catch (err) {
        alertEl.textContent = err.message;
        alertEl.className = "alert alert-danger";
      }
    });
  }

  if (typeof onReady === "function") {
    await onReady(user);
  }
}

window.initRoleDashboard = initRoleDashboard;
