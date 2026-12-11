const IS_NATIVE_APP =
  ["capacitor:", "ionic:", "file:"].includes(window.location.protocol) ||
  (window.location.hostname === "localhost" && window.location.protocol === "https:");
const CLOUD_ORIGIN = "https://ayuorbit.onrender.com";
const API_BASE = IS_NATIVE_APP ? `${CLOUD_ORIGIN}/api/v1` : "/api/v1";

const AyuAPI = {
  resolveUrl(path) {
    if (!path) return path;
    if (IS_NATIVE_APP && path.startsWith("/api/")) {
      return `${CLOUD_ORIGIN}${path}`;
    }
    return path;
  },

  getWsUrl(path) {
    if (IS_NATIVE_APP) {
      return `wss://ayuorbit.onrender.com/api/v1${path}`;
    }
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${proto}//${window.location.host}/api/v1${path}`;
  },

  getAccessToken() {
    return localStorage.getItem("ayu_access_token");
  },

  getRefreshToken() {
    return localStorage.getItem("ayu_refresh_token");
  },

  setSession(tokenResponse) {
    localStorage.setItem("ayu_access_token", tokenResponse.access_token);
    localStorage.setItem("ayu_refresh_token", tokenResponse.refresh_token);
    localStorage.setItem("ayu_user", JSON.stringify(tokenResponse.user));
    if (tokenResponse.user?.preferred_language) {
      localStorage.setItem("ayu_lang", tokenResponse.user.preferred_language);
    }
  },

  clearSession() {
    localStorage.removeItem("ayu_access_token");
    localStorage.removeItem("ayu_refresh_token");
    localStorage.removeItem("ayu_user");
  },

  async refreshAccessToken() {
    const refreshToken = this.getRefreshToken();
    if (!refreshToken) return false;
    const res = await fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!res.ok) {
      this.clearSession();
      return false;
    }
    const data = await res.json();
    this.setSession(data);
    return true;
  },

  async request(path, options = {}, retry = true) {
    const headers = { ...(options.headers || {}) };
    if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    const token = this.getAccessToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
    if (response.status === 401 && retry && this.getRefreshToken()) {
      const refreshed = await this.refreshAccessToken();
      if (refreshed) {
        return this.request(path, options, false);
      }
    }

    let payload = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      payload = await response.json();
    } else {
      payload = await response.text();
    }

    if (!response.ok) {
      const detail =
        (payload && payload.detail && typeof payload.detail === "string" && payload.detail) ||
        (payload &&
          Array.isArray(payload.detail) &&
          payload.detail
            .map((e) => {
              const field = Array.isArray(e.loc) && e.loc.length ? e.loc[e.loc.length - 1] : null;
              return field && field !== "body" ? `${field}: ${e.msg}` : e.msg;
            })
            .join("; ")) ||
        `Request failed (${response.status})`;
      throw new Error(detail);
    }
    return payload;
  },
};

window.AyuAPI = AyuAPI;
