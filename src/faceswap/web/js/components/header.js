import { h, replace } from "../dom.js";
import { icon, logo } from "../icons.js";
import { t } from "../i18n.js";
import { store } from "../store.js";
import { segmented } from "./controls.js";

export function Header({ openPrefs }) {
  const modes = segmented({
    label: "Mode",
    size: "seg--lg",
    value: store.get().mode,
    options: [
      { value: "photo", label: t("mode.photo"), icon: "image" },
      { value: "video", label: t("mode.video"), icon: "video" },
      { value: "live", label: t("mode.live"), icon: "webcam" },
    ],
    onChange: (mode) => store.set({ mode, inspectorOpen: false }),
  });

  const dot = h("span", { class: "dot" });
  const device = h("span", { class: "engine__device" });
  const gpu = h("span", { class: "engine__gpu ellipsis muted" });
  const state = h("span", { class: "engine__state" });
  const engine = h("button", { type: "button", class: "engine tooltip", "data-tip": t("engine.tip"), onclick: () => openPrefs("general") },
    dot, device, h("span", { class: "engine__sep" }), gpu, h("span", { class: "engine__sep" }), state);

  const local = h("span", { class: "local tooltip", tabindex: "0", "data-tip": t("local.tip") },
    icon("lock", 14), h("span", { class: "local__label" }, t("local")));

  const inspectorBtn = h("button", {
    type: "button", class: "icon-btn inspector-toggle", "aria-label": t("inspector.toggle"), title: t("inspector.toggle"),
    onclick: () => store.set((s) => ({ inspectorOpen: !s.inspectorOpen })),
  }, icon("sliders", 16));

  const el = h("header", { class: "header" },
    h("div", { class: "brand" }, logo(18), h("span", { class: "brand__name" }, "Face Swap"), h("span", { class: "brand__ver" })),
    h("nav", { class: "header__modes", "aria-label": "Mode" }, modes.el),
    h("div", { class: "header__right" },
      engine, local, h("span", { class: "header__divider" }), inspectorBtn,
      h("button", { type: "button", class: "icon-btn", "aria-label": t("prefs"), title: t("prefs"), onclick: () => openPrefs("general") }, icon("settings", 16))));

  function update(s) {
    modes.set(s.mode);
    inspectorBtn.setAttribute("aria-pressed", String(s.inspectorOpen));
    el.querySelector(".brand__ver").textContent = s.status ? `v${s.status.version}` : "";
    if (!s.online) {
      dot.className = "dot dot--error"; device.textContent = "—"; gpu.textContent = ""; state.textContent = t("engine.offline");
      return;
    }
    const running = s.job?.state === "running" || s.live.running;
    dot.className = `dot ${running ? "dot--busy" : "dot--ok"}`;
    device.textContent = s.status?.device || "";
    replace(gpu, s.status?.gpu || "");
    gpu.hidden = !s.status?.gpu;
    gpu.previousElementSibling.hidden = !s.status?.gpu;
    state.textContent = running
      ? (s.job?.state === "running" ? `${t("engine.busy")} ${Math.round((s.job.progress || 0) * 100)}%` : t("live.running"))
      : t("engine.ready");
  }

  return { el, update };
}
