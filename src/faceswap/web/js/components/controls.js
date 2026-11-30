// each control returns {el, set()} so panels can update in place
import { h } from "../dom.js";
import { icon } from "../icons.js";

export function segmented({ options, value, onChange, block = false, size = "", label }) {
  const buttons = options.map((o) =>
    h("button", {
      type: "button", role: "radio", class: "seg__item", "aria-checked": String(o.value === value),
      disabled: o.disabled, title: o.title,
      onclick: () => onChange(o.value),
    }, o.icon && icon(o.icon, 14), o.sub ? h("span", {}, o.label) : o.label, o.sub && h("span", { class: "seg__sub" }, o.sub)));
  const el = h("div", { class: `seg ${block ? "seg--block" : ""} ${size}`, role: "radiogroup", "aria-label": label }, buttons);
  el.addEventListener("keydown", (e) => {
    if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return;
    const enabled = options.filter((o) => !o.disabled);
    const i = enabled.findIndex((o) => o.value === value);
    const next = enabled[(i + (e.key === "ArrowRight" ? 1 : -1) + enabled.length) % enabled.length];
    onChange(next.value);
    buttons[options.indexOf(next)].focus();
  });
  return {
    el,
    set(v) { value = v; buttons.forEach((b, i) => b.setAttribute("aria-checked", String(options[i].value === v))); },
    setDisabled(map) { buttons.forEach((b, i) => { b.disabled = !!map[options[i].value]; }); },
  };
}

export function slider({ label, min, max, step, value, format = (v) => v, onInput, onChange, note }) {
  const out = h("span", { class: "field__value" }, format(value));
  const input = h("input", { type: "range", class: "slider", min, max, step, value, "aria-label": label });
  const fill = () => input.style.setProperty("--fill", `${((input.value - min) / (max - min)) * 100}%`);
  fill();
  input.addEventListener("input", () => { fill(); out.textContent = format(+input.value); onInput?.(+input.value); });
  input.addEventListener("change", () => onChange?.(+input.value));
  const noteEl = note ? h("span", { class: "field__note" }, note) : null;
  const el = h("label", { class: "field" },
    h("span", { class: "field__head" }, h("span", { class: "field__label" }, label), out),
    input, noteEl);
  return {
    el,
    set(v) { input.value = v; fill(); out.textContent = format(+v); },
    setDisabled(d) { input.disabled = d; el.classList.toggle("field--disabled", d); },
  };
}

export function toggle({ label, note, value, onChange }) {
  const input = h("input", { type: "checkbox", class: "switch", role: "switch", checked: value });
  input.addEventListener("change", () => onChange(input.checked));
  const noteEl = h("span", { class: "switch-row__note", hidden: !note }, note || "");
  const el = h("label", { class: "switch-row" },
    h("span", { class: "switch-row__text" }, h("span", { class: "switch-row__label" }, label), noteEl),
    input);
  return {
    el,
    set(v) { input.checked = v; },
    setNote(text) { noteEl.textContent = text || ""; noteEl.hidden = !text; },
    setDisabled(d) { input.disabled = d; el.classList.toggle("field--disabled", d); },
  };
}

export function select({ label, options, value, onChange }) {
  const sel = h("select", { class: "select", "aria-label": label },
    options.map((o) => h("option", { value: o.value, selected: o.value === value }, o.label)));
  sel.addEventListener("change", () => onChange(sel.value));
  const el = label
    ? h("label", { class: "field" }, h("span", { class: "field__head" }, h("span", { class: "field__label" }, label)), sel)
    : sel;
  return {
    el,
    set(v) { sel.value = v; },
    setOptions(opts, v) {
      sel.replaceChildren(...opts.map((o) => h("option", { value: o.value }, o.label)));
      if (v !== undefined) sel.value = v;
    },
  };
}

export function group({ id, title, open = true, children, summary }) {
  let isOpen = (() => { try { return JSON.parse(localStorage.getItem(`faceswap.group.${id}`) ?? String(open)); } catch { return open; } })();
  const sum = h("span", { class: "group__summary" }, summary || "");
  const body = h("div", { class: "group__body", id: `grp-${id}` }, children);
  const btn = h("button", { type: "button", class: "group__toggle", "aria-expanded": String(isOpen), "aria-controls": `grp-${id}` },
    title, sum, icon("chevron", 14));
  const el = h("section", { class: "group", "data-open": String(isOpen) }, btn, body);
  btn.addEventListener("click", () => {
    isOpen = !isOpen;
    el.dataset.open = String(isOpen);
    btn.setAttribute("aria-expanded", String(isOpen));
    try { localStorage.setItem(`faceswap.group.${id}`, JSON.stringify(isOpen)); } catch { /* ignore */ }
  });
  return { el, setSummary: (s) => { sum.textContent = s; }, body };
}

export function dropRow({ title, hint, iconName, onClick }) {
  return h("button", { type: "button", class: "drop", onclick: onClick },
    h("span", { class: "drop__icon" }, icon(iconName, 16)),
    h("span", { class: "drop__text" }, h("span", { class: "drop__title" }, title), h("span", { class: "drop__hint" }, hint)));
}
