import { h } from "../dom.js";
import { icon } from "../icons.js";
import { t, has } from "../i18n.js";

let root;

export function toast({ title, body, kind = "info", timeout = 6000 }) {
  root ??= document.body.appendChild(h("div", { class: "toasts", role: "status", "aria-live": "polite" }));
  const close = () => { el.classList.add("is-leaving"); setTimeout(() => el.remove(), 220); };
  const el = h("div", { class: `toast toast--${kind}` },
    icon(kind === "error" ? "alert" : kind === "ok" ? "check" : "info", 16),
    h("div", {}, h("div", { class: "toast__title" }, title), body && h("div", { class: "toast__body" }, body)),
    h("button", { type: "button", class: "icon-btn icon-btn--sm", "aria-label": t("close"), onclick: close }, icon("x", 14)));
  root.append(el);
  if (timeout) setTimeout(close, timeout);
}

export function toastError(err) {
  const code = err?.code || "internal";
  const key = has(`err.${code}`) ? `err.${code}` : "err.internal";
  toast({ kind: "error", title: t("err.title"), body: t(key) + (code === "internal" && err?.detail ? ` (${err.detail})` : "") });
}
