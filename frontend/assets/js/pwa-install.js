let deferredInstallPrompt = null;

window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  deferredInstallPrompt = e;
  document.querySelectorAll("[data-pwa-install-btn]").forEach((btn) => {
    btn.classList.remove("d-none");
  });
});

function showInstallGuideOverlay() {
  let modal = document.getElementById("ayuInstallGuideOverlay");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "ayuInstallGuideOverlay";
    modal.style.cssText =
      "position:fixed;inset:0;z-index:2000;background:rgba(15,23,42,0.55);display:flex;align-items:center;justify-content:center;padding:1rem;";
    const card = document.createElement("div");
    card.className = "card-ayu p-4 bg-white";
    card.style.maxWidth = "440px";
    card.style.width = "100%";

    const title = document.createElement("h3");
    title.className = "h5 fw-bold text-teal mb-2";
    title.textContent = "Install AyuOrbit Mobile App";

    const p1 = document.createElement("p");
    p1.className = "small text-secondary mb-2";
    p1.textContent = "Open this link on your phone (same Wi-Fi) or add directly from your browser:";

    const urlBox = document.createElement("div");
    urlBox.className = "p-2 rounded bg-light border small fw-semibold text-break mb-3";
    urlBox.textContent = window.location.origin;

    const list = document.createElement("ul");
    list.className = "small text-secondary ps-3 mb-3";
    [
      "Android (Chrome): Tap menu (⋮) -> 'Add to Home screen' -> 'Install'.",
      "iPhone / iPad (Safari): Tap Share (↑) -> 'Add to Home Screen' -> 'Add'.",
      "Desktop (Chrome / Edge): Click the install icon in the address bar (or use localhost / HTTPS).",
    ].forEach((step) => {
      const li = document.createElement("li");
      li.className = "mb-1";
      li.textContent = step;
      list.appendChild(li);
    });

    const btnRow = document.createElement("div");
    btnRow.className = "d-flex gap-2 justify-content-end";

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "btn btn-sm btn-ayu-outline";
    copyBtn.textContent = "Copy Link";
    copyBtn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(window.location.origin);
        copyBtn.textContent = "Copied!";
      } catch {
        copyBtn.textContent = window.location.origin;
      }
    });

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "btn btn-sm btn-ayu-primary";
    closeBtn.textContent = "Got It";
    closeBtn.addEventListener("click", () => {
      modal.style.display = "none";
    });

    btnRow.append(copyBtn, closeBtn);
    card.append(title, p1, urlBox, list, btnRow);
    modal.appendChild(card);
    modal.addEventListener("click", (ev) => {
      if (ev.target === modal) modal.style.display = "none";
    });
    document.body.appendChild(modal);
  } else {
    modal.style.display = "flex";
  }
}

async function triggerPWAInstall() {
  if (deferredInstallPrompt) {
    deferredInstallPrompt.prompt();
    await deferredInstallPrompt.userChoice;
    deferredInstallPrompt = null;
    return;
  }
  showInstallGuideOverlay();
}

document.addEventListener("DOMContentLoaded", () => {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => null);
  }
  document.querySelectorAll("[data-pwa-install-btn]").forEach((btn) => {
    btn.classList.remove("d-none");
    btn.addEventListener("click", triggerPWAInstall);
  });
});
