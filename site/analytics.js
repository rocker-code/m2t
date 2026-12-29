// Loaded after app.js only in configured Pages builds.
if (location.origin === "https://m2t.run" && !redirecting) {
  setupAnalytics(document.currentScript.dataset.id);
}

function setupAnalytics(id) {
  const key = "m2t.analytics";
  const panel = document.querySelector("#analytics");
  const preferences = document.querySelector("#preferences");
  const locale = document.documentElement.lang;
  let started = false;

  function choice() {
    try {
      const saved = localStorage.getItem(key);
      return saved === "yes" || saved === "no" ? saved : null;
    } catch {
      return null;
    }
  }

  function gtag() {
    window.dataLayer.push(arguments);
  }

  function start() {
    if (started) return;
    started = true;
    window.dataLayer = window.dataLayer || [];
    gtag("js", new Date());
    gtag("config", id, {
      page_location: location.origin + location.pathname,
      page_referrer: document.referrer.startsWith("https://") ? new URL(document.referrer).origin : "",
      site_locale: locale,
      allow_google_signals: false,
      allow_ad_personalization_signals: false,
    });
    const script = document.createElement("script");
    script.async = true;
    script.referrerPolicy = "no-referrer";
    script.src = "https://www.googletagmanager.com/gtag/js?id=" + id;
    document.head.append(script);
  }

  function stop() {
    window["ga-disable-" + id] = true;
    for (const entry of document.cookie.split(";")) {
      const name = entry.split("=")[0].trim();
      if (name === "_ga" || name === "_ga_" + id.slice(2)) {
        document.cookie = name + "=; Max-Age=0; Path=/; Domain=m2t.run";
        document.cookie = name + "=; Max-Age=0; Path=/";
      }
    }
    location.reload();
  }

  function sync() {
    const state = choice();
    if (started && state !== "yes") return stop();
    preferences.hidden = false;
    preferences.querySelector("span").textContent = state === "yes" ? panel.dataset.enabled : panel.dataset.disabled;
    panel.hidden = state !== null;
    if (!state) document.querySelector("header").after(panel);
    preferences.ariaExpanded = String(!panel.hidden);
    if (state === "yes") start();
  }

  preferences.addEventListener("click", () => {
    preferences.after(panel);
    panel.hidden = false;
    preferences.ariaExpanded = "true";
    panel.querySelector("button").focus();
  });
  panel.addEventListener("click", event => {
    const button = event.target.closest("button");
    if (!button) return;
    try {
      localStorage.setItem(key, button.value);
    } catch {
      // Storage can become unavailable even after an earlier grant.
      if (started) return stop();
      panel.hidden = true;
      preferences.ariaExpanded = "false";
      if (preferences.parentElement === panel.parentElement) preferences.focus();
      return;
    }
    sync();
    if (preferences.parentElement === panel.parentElement) preferences.focus();
  });
  window.addEventListener("storage", event => {
    if (event.key === key || event.key === null) sync();
  });
  window.addEventListener("pageshow", event => {
    if (event.persisted) sync();
  });

  function track(name, params = {}) {
    if (started && choice() === "yes") gtag("event", name, { site_locale: locale, ...params });
  }

  document.addEventListener("install-prompt-copied", () => track("copy_install_prompt"));
  document.addEventListener("click", event => {
    const link = event.target.closest("a");
    if (!link || event.defaultPrevented) return;
    if (link.closest("#language") && link.lang && link.lang !== locale) {
      track("change_language", { target_locale: link.lang });
    }
    if (link.origin !== "https://github.com") return;
    const root = "/rocker-code/m2t";
    if (link.pathname === root) track("click_github");
    if (link.pathname === root + "/wiki" || link.pathname.startsWith(root + "/blob/main/docs/")) {
      track("click_documentation");
    }
  }, true);
  sync();
}
