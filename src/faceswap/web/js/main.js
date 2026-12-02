import { h } from "./dom.js";
import { initLang, t } from "./i18n.js";
import { store } from "./store.js";
import * as A from "./actions.js";
import { Header } from "./components/header.js";
import { Rail } from "./components/rail.js";
import { Stage } from "./components/viewer.js";
import { Inspector } from "./components/inspector.js";
import { Preferences, askConsent, showShortcuts } from "./components/dialogs.js";

async function main() {
  // labels are created once, so the language has to be known first
  const first = await fetch("/api/status", { credentials: "same-origin" }).then((r) => r.json()).catch(() => null);
  initLang(first?.lang);

  A.hooks.askConsent = () => askConsent();
  const prefs = Preferences();
  const header = Header({ openPrefs: (id) => prefs.open(id) });
  const rail = Rail();
  const stage = Stage();
  const inspector = Inspector();
  const scrim = h("div", { class: "scrim", onclick: () => store.set({ inspectorOpen: false }) });

  const app = h("div", { class: "app" }, header.el,
    h("div", { class: "workspace" }, rail.el, stage.el, inspector.el), scrim);
  document.getElementById("app").replaceWith(app);

  const render = (s, changed = Object.keys(s)) => {
    app.classList.toggle("inspector-open", s.inspectorOpen);
    app.dataset.mode = s.mode;
    header.update(s);
    rail.update(s);
    stage.update(s);
    inspector.update(s, changed);
  };
  store.subscribe(render);
  render(store.get());
  await A.boot();

  const modes = { 1: "photo", 2: "video", 3: "live" };
  document.addEventListener("keydown", (e) => {
    const s = store.get();
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      if (s.mode === "photo") A.swapPhoto();
      else if (s.mode === "video") (s.job?.state === "running" ? A.stopJob() : A.renderVideo());
      return;
    }
    const typing = e.target.closest?.("input, select, textarea, [contenteditable]");
    if (typing || e.ctrlKey || e.metaKey || e.altKey || document.querySelector("dialog[open]")) return;
    if (modes[e.key]) store.set({ mode: modes[e.key] });
    else if (e.key === "?") showShortcuts();
  });

  setInterval(() => { if (document.visibilityState === "visible" && store.get().job?.state !== "running") A.refreshStatus(); }, 15000);
  window.addEventListener("online", A.refreshStatus);
  document.addEventListener("paste", (e) => {
    if (e.target.closest?.("input, textarea")) return;
    const files = [...(e.clipboardData?.files || [])];
    if (files.length) { e.preventDefault(); A.receiveFiles(files); }
  });
  window.addEventListener("beforeunload", (e) => {
    if (store.get().job?.state === "running" || store.get().live.running) e.preventDefault();
  });
  document.title = `Face Swap · ${t(`mode.${store.get().mode}`)}`;
  store.subscribe((s, c) => { if (c.includes("mode")) document.title = `Face Swap · ${t(`mode.${s.mode}`)}`; });
}

main();
