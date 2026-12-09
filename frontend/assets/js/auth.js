const ROLE_DASHBOARD_MAP = {
  elderly: "/elderly/index.html",
  family: "/family/index.html",
  guardian: "/family/index.html",
  caregiver: "/caregiver/index.html",
  doctor: "/doctor/index.html",
  home_admin: "/admin/index.html",
  super_admin: "/admin/index.html",
};

const AyuAuth = {
  getDashboardUrl(roleName) {
    return ROLE_DASHBOARD_MAP[roleName] || "/index.html";
  },

  async requireSession(allowedRoles = null) {
    if (!window.AyuAPI.getAccessToken()) {
      window.location.href = "/login.html";
      return null;
    }
    try {
      const user = await window.AyuAPI.request("/auth/me");
      localStorage.setItem("ayu_user", JSON.stringify(user));
      if (allowedRoles && !allowedRoles.includes(user.role_name)) {
        window.location.href = this.getDashboardUrl(user.role_name);
        return null;
      }
      return user;
    } catch {
      window.AyuAPI.clearSession();
      window.location.href = "/login.html";
      return null;
    }
  },

  async logout() {
    try {
      await window.AyuAPI.request("/auth/logout", { method: "POST" });
    } catch {
      // Ignore network errors during logout cleanup
    } finally {
      window.AyuAPI.clearSession();
      window.location.href = "/login.html";
    }
  },
};

window.AyuAuth = AyuAuth;
