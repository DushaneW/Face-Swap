import { h, replace, fmtBytes } from "../dom.js";
import { icon, logo } from "../icons.js";
import { t, getLang, setLang } from "../i18n.js";
import { store } from "../store.js";
import * as A from "../actions.js";
import { select } from "./controls.js";

function dialog(cls = "") {
  const el = h("dialog", { class: `dialog ${cls}` });
  document.body.append(el);
  el.addEventListener("click", (e) => { if (e.target === el) el.close("cancel"); });
  return el;
}

const closeBtn = (dlg) => h("button", { type: "button", class: "icon-btn", "aria-label": t("close"), onclick: () => dlg.close("cancel") }, icon("x", 16));

export function askConsent({ readOnly = false } = {}) {
  const dlg = dialog("dialog--narrow");
  return new Promise((resolve) => {
    replace(dlg,
      h("div", { class: "dialog__head" }, h("h2", { class: "dialog__title" }, t("consent.title")), closeBtn(dlg)),
      h("div", { class: "consent" },
        h("p", { class: "consent__lead" }, t("consent.lead")),
        h("ul", {}, h("li", {}, t("consent.c1")), h("li", {}, t("consent.c2")), h("li", {}, t("consent.c3")))),
      h("div", { class: "dialog__foot" },
        readOnly
          ? h("button", { type: "button", class: "btn", onclick: () => dlg.close("cancel") }, t("close"))
          : [h("button", { type: "button", class: "btn", onclick: () => dlg.close("cancel") }, t("consent.cancel")),
             h("button", { type: "button", class: "btn btn--primary", autofocus: true, onclick: () => dlg.close("ok") }, t("consent.accept"))]));
    dlg.addEventListener("close", () => { resolve(dlg.returnValue === "ok"); dlg.remove(); }, { once: true });
    dlg.showModal();
  });
}

export function showShortcuts() {
  const dlg = dialog("dialog--narrow");
  const rows = [
    [["Ctrl", "Enter"], t("keys.run")],
    [["Ctrl", "V"], t("keys.paste")],
    [["1"], t("mode.photo")],
    [["2"], t("mode.video")],
    [["3"], t("mode.live")],
    [["?"], t("keys.help")],
  ];
  replace(dlg,
    h("div", { class: "dialog__head" }, h("h2", { class: "dialog__title" }, t("keys.title")), closeBtn(dlg)),
    h("table", { class: "models shortcuts" }, h("tbody", {}, rows.map(([keys, label]) => h("tr", {},
      h("td", {}, keys.map((k) => h("span", { class: "kbd" }, k))),
      h("td", { class: "models__purpose" }, label))))));
  dlg.addEventListener("close", () => dlg.remove(), { once: true });
  dlg.showModal();
}

export function Preferences() {
  const dlg = dialog();
  const panel = h("div", { class: "prefs__panel" });
  const tabs = [
    { id: "general", label: t("prefs.general"), icon: "sliders" },
    { id: "models", label: t("prefs.models"), icon: "box" },
    { id: "about", label: t("prefs.about"), icon: "info" },
  ];
  let current = "general";
  const tabBtns = tabs.map((tb) => h("button", {
    type: "button", role: "tab", class: "prefs__tab", "aria-selected": "false",
    onclick: () => show(tb.id),
  }, icon(tb.icon, 14), tb.label));

  replace(dlg,
    h("div", { class: "dialog__head" }, h("h2", { class: "dialog__title" }, t("prefs")), closeBtn(dlg)),
    h("div", { class: "prefs" }, h("nav", { class: "prefs__nav", role: "tablist" }, tabBtns), panel));

  function general(s) {
    const lang = select({
      options: [{ value: "pl", label: "Polski" }, { value: "en", label: "English" }],
      value: getLang(), onChange: (v) => { setLang(v); location.reload(); },
    });
    const busy = s.job?.state === "running" || s.live.running;
    const device = select({
      options: (s.status?.devices || []).map((d) => ({ value: d, label: d.toUpperCase() })),
      value: s.status?.device, onChange: (v) => A.setDevice(v),
    });
    device.el.disabled = busy;
    return [
      h("div", { class: "prefs__block" },
        h("div", { class: "row-setting" },
          h("div", {}, h("div", { class: "row-setting__label" }, t("prefs.device")),
            h("div", { class: "row-setting__note" }, busy ? t("prefs.deviceBusy") : t("prefs.deviceNote"))),
          device.el),
        h("div", { class: "row-setting" },
          h("div", {}, h("div", { class: "row-setting__label" }, t("prefs.language"))), lang.el)),
      h("div", { class: "prefs__block" },
        h("div", { class: "row-setting" },
          h("div", {}, h("div", { class: "row-setting__label" }, t("prefs.consent")),
            h("div", { class: "row-setting__note" }, s.session.consent ? t("prefs.consentAccepted") : "")),
          h("div", {}, h("button", { type: "button", class: "btn", onclick: () => askConsent({ readOnly: s.session.consent }).then((ok) => ok && A.ensureConsent()) }, t("prefs.consentView"))))),
    ];
  }

  function models(s) {
    const list = s.status?.models || [];
    const ready = list.filter((m) => m.ready);
    const job = s.modelsJob;
    const missingReq = list.filter((m) => m.required && !m.ready);
    const missingAll = list.filter((m) => !m.ready);
    const mb = (arr) => arr.reduce((a, m) => a + m.size_mb, 0);
    return [
      h("p", { class: "prefs__lead" }, t("models.lead")),
      h("div", { class: "models__bar" },
        job
          ? [h("span", { class: "models__summary" }, t("models.downloading", { name: job.detail || "…" })),
             h("div", { class: "progress" }, h("div", { class: "progress__bar", style: { width: `${(job.progress || 0) * 100}%` } }))]
          : [h("span", { class: "models__summary" }, t("models.summary", { a: ready.length, b: list.length, mb: mb(ready) })),
             missingReq.length > 0 && h("button", { type: "button", class: "btn btn--primary", style: { height: "28px", fontSize: "12px" }, onclick: () => A.downloadModels("required") },
               icon("download", 14), `${t("models.getRequired")} · ${fmtBytes(mb(missingReq) * 1024 ** 2)}`),
             missingAll.length > 0 && h("button", { type: "button", class: "btn", onclick: () => A.downloadModels("all") },
               `${t("models.getAll")} · ${fmtBytes(mb(missingAll) * 1024 ** 2)}`)]),
      h("table", { class: "models" },
        h("thead", {}, h("tr", {},
          h("th", {}, t("models.col.file")), h("th", {}, t("models.col.purpose")),
          h("th", { style: { textAlign: "right" } }, t("models.col.size")), h("th", {}, t("models.col.state")))),
        h("tbody", {}, list.map((m) => h("tr", {},
          h("td", { class: "models__file" }, m.name),
          h("td", { class: "models__purpose" }, t(`purpose.${m.purpose}`), m.required && h("span", { class: "faint" }, ` · ${t("models.required")}`)),
          h("td", { class: "models__size" }, `${m.size_mb} MB`),
          h("td", { class: `models__state ${m.ready ? "models__state--ready" : ""}` },
            m.ready ? [icon("check", 12), t("models.ready")]
              : job?.detail === m.name ? `${Math.round((job.progress || 0) * 100)}%` : t("models.notReady")))))),
    ];
  }

  function about(s) {
    const steps = ["SCRFD", "ArcFace", "InSwapper · pixel boost", "BiSeNet / XSeg", "GFPGAN · CodeFormer · GPEN"];
    return [h("div", { class: "about" },
      h("div", { style: { display: "flex", alignItems: "center", gap: "10px" } }, logo(22),
        h("div", {}, h("div", { style: { fontWeight: 600, color: "var(--text)" } }, "Face Swap"),
          h("div", { class: "mono faint" }, `v${s.status?.version || ""} · ONNX Runtime · ${(s.status?.device || "").toUpperCase()}`))),
      h("p", {}, t("about.what")),
      h("div", {}, h("h4", {}, t("about.pipeline")),
        h("div", { class: "pipeline" }, steps.flatMap((x, i) => i ? [h("span", { class: "pipeline__arrow" }, "→"), h("span", {}, x)] : [h("span", {}, x)]))),
      h("div", {}, h("h4", {}, t("about.rules")), h("ul", {}, h("li", {}, t("about.r1")), h("li", {}, t("about.r2")), h("li", {}, t("about.r3")))),
      h("div", {}, h("h4", {}, t("about.licenses")), h("ul", {}, h("li", {}, t("about.l1")), h("li", {}, t("about.l2")), h("li", {}, t("about.l3")))))];
  }

  const views = { general, models, about };
  let key = "";
  function render(s, force = false) {
    if (!dlg.open) return;
    const k = JSON.stringify([current, s.status?.device, s.status?.models?.map((m) => m.ready), s.modelsJob?.detail, Math.round((s.modelsJob?.progress || 0) * 100), s.session.consent, s.job?.state, s.live.running]);
    if (!force && k === key) return;
    key = k;
    const scroll = panel.scrollTop;
    replace(panel, views[current](s));
    panel.scrollTop = scroll;
  }

  function show(id) {
    current = id;
    tabBtns.forEach((b, i) => b.setAttribute("aria-selected", String(tabs[i].id === id)));
    render(store.get(), true);
  }

  store.subscribe((s) => render(s));

  return {
    open(id = "general") {
      if (!dlg.open) dlg.showModal();
      show(id);
      A.refreshStatus();
    },
  };
}
