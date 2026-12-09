# AyuOrbit Mobile Application (Android & iOS)

AyuOrbit provides **two mobile app options** sharing the same responsive UI and FastAPI backend:

## Option 1: Installable Mobile App (PWA — Works Immediately)
1. Start the AyuOrbit backend server (`uvicorn backend.main:app --host 0.0.0.0 --port 8000`).
2. Open the app URL on your Android (Chrome) or iPhone (Safari) browser.
3. Tap **Install App** (or Chrome `⋮ -> Install app` / Safari `Share -> Add to Home Screen`).
4. AyuOrbit launches full-screen as a standalone mobile app with app icons, bottom mobile navigation, and offline shell caching.

## Option 2: Native Android APK / iOS App (Capacitor)
*(Requires Node.js + Android Studio for Android, or Xcode on macOS for iOS — not preinstalled on this environment.)*

1. Update `frontend/assets/js/api.js` `API_BASE` to your deployed HTTPS backend URL (e.g. `https://api.yourdomain.com/api/v1`).
2. From `e:\AyuOrbit\mobile`:
   ```bash
   npm install
   npx cap add android
   npx cap sync
   npx cap open android
   ```
3. Build the signed `.apk` / `.aab` inside Android Studio.
