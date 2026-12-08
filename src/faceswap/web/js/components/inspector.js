import { h, replace, debounce } from "../dom.js";
import { icon } from "../icons.js";
import { t, facesLabel } from "../i18n.js";
import { store, setSetting } from "../store.js";
import * as A from "../actions.js";
import { segmented, slider, toggle, select, group } from "./controls.js";
import { camera } from "./live.js";

const ENH_MODEL = { gfpgan: "gfpgan_1.4", codeformer: "codeformer", gpen: "gpen_bfr_512" };
const pct = (v) => `${Math.round(v * 100)}%`;
const fix2 = (v) => v.toFixed(2);

export function Inspector() {
  const S = () => store.get().settings;
  const redetect = debounce(() => A.redetect(), 250);

  const quality = segmented({
    block: true, size: "seg--stack", label: t("insp.quality"), value: S().boost,
    options: [
      { value: 1, label: t("q.fast"), sub: "128 px" },
      { value: 2, label: t("q.balanced"), sub: "256 px" },
      { value: 4, label: t("q.best"), sub: "512 px" },
    ],
    onChange: (v) => setSetting("boost", v),
  });
  const qualityNote = h("span", { class: "field__note" }, t("insp.qualityNote"));
  const presets = () => store.get().status?.presets || {};
  const presetSeg = segmented({
    block: true, label: t("insp.preset"), value: null,
    options: ["fast", "balanced", "best"].map((name) => ({ value: name, label: t(`preset.${name}`) })),
    onChange: (name) => { const p = presets()[name]; if (p) store.set((s) => ({ settings: { ...s.settings, ...p } })); },
  });
  const activePreset = (st) =>
    Object.entries(presets()).find(([, p]) => Object.entries(p).every(([k, v]) => st[k] === v))?.[0] ?? null;
  const gSwap = group({ id: "swap", title: t("insp.swap"), children: [
    h("div", { class: "field" }, h("span", { class: "field__label" }, t("insp.preset")), presetSeg.el,
      h("span", { class: "field__note" }, t("insp.presetNote"))),
    h("div", { class: "field" }, h("span", { class: "field__label" }, t("insp.quality")), quality.el, qualityNote),
  ] });

  const enhancer = select({
    label: t("insp.enhancer"), value: S().enhancer || "none",
    options: [
      { value: "none", label: t("enh.none") },
      { value: "gfpgan", label: "GFPGAN 1.4" },
      { value: "codeformer", label: "CodeFormer" },
      { value: "gpen", label: "GPEN-BFR 512" },
    ],
    onChange: (v) => setSetting("enhancer", v === "none" ? null : v),
  });
  const enhNote = h("span", { class: "field__note" });
  const strength = slider({ label: t("insp.strength"), min: 0, max: 1, step: 0.05, value: S().enhancer_strength, format: pct, onChange: (v) => setSetting("enhancer_strength", v) });
  const fidelity = slider({ label: t("insp.fidelity"), min: 0, max: 1, step: 0.05, value: S().codeformer_fidelity, format: pct, onChange: (v) => setSetting("codeformer_fidelity", v) });
  const gEnh = group({ id: "enhance", title: t("insp.enhance"), children: [h("div", { class: "field" }, enhancer.el, enhNote), strength.el, fidelity.el] });

  const parser = toggle({ label: t("insp.parser"), note: t("insp.parserNote"), value: S().face_parser, onChange: (v) => setSetting("face_parser", v) });
  const occlusion = toggle({ label: t("insp.occlusion"), note: t("insp.occlusionNote"), value: S().occlusion, onChange: (v) => setSetting("occlusion", v) });
  const keepMouth = toggle({ label: t("insp.keepMouth"), note: t("insp.keepMouthNote"), value: S().keep_mouth, onChange: (v) => setSetting("keep_mouth", v) });
  const color = toggle({ label: t("insp.color"), value: S().color_fix, onChange: (v) => setSetting("color_fix", v) });
  const blur = slider({ label: t("insp.blur"), min: 0, max: 1, step: 0.05, value: S().mask_blur, format: pct, onChange: (v) => setSetting("mask_blur", v) });
  const gMask = group({ id: "mask", title: t("insp.mask"), children: [parser.el, occlusion.el, keepMouth.el, color.el, blur.el] });

  const threshold = slider({
    label: t("insp.threshold"), min: 0.1, max: 0.9, step: 0.05, value: S().det_threshold, format: fix2,
    note: t("insp.thresholdNote"),
    onChange: (v) => { setSetting("det_threshold", v); if (store.get().mode === "photo") redetect(); },
  });
  const detSize = segmented({
    block: true, size: "seg--stack", label: t("insp.detSize"), value: S().det_size,
    options: [
      { value: 640, label: t("insp.detNormal"), sub: "640 px" },
      { value: 1024, label: t("insp.detLarge"), sub: "1024 px" },
      { value: 1280, label: t("insp.detMax"), sub: "1280 px" },
    ],
    onChange: (v) => { setSetting("det_size", v); if (store.get().mode === "photo") redetect(); },
  });
  const gDet = group({ id: "detect", title: t("insp.detect"), open: false, children: [
    threshold.el,
    h("div", { class: "field" }, h("span", { class: "field__label" }, t("insp.detSize")), detSize.el,
      h("span", { class: "field__note" }, t("insp.detSizeNote"))),
  ] });

  const smoothing = slider({ label: t("insp.smoothing"), min: 0, max: 0.9, step: 0.05, value: S().smoothing, format: pct, onChange: (v) => setSetting("smoothing", v) });
  const refThr = slider({ label: t("insp.refThreshold"), min: 0.1, max: 0.8, step: 0.05, value: S().reference_threshold, format: fix2, onChange: (v) => setSetting("reference_threshold", v) });
  const gVideo = group({ id: "video", title: t("insp.video"), children: [smoothing.el, refThr.el] });

  const watermark = toggle({ label: t("insp.watermark"), note: t("insp.watermarkNote"), value: S().watermark, onChange: (v) => setSetting("watermark", v) });
  const gOut = group({ id: "output", title: t("insp.output"), children: [watermark.el] });

  const hint = h("div", { class: "action__hint" });
  const row = h("div", { class: "action__row" });
  const footer = h("div", { class: "action" }, row, hint);

  const el = h("aside", { class: "inspector", "aria-label": t("inspector.toggle") },
    h("div", { class: "inspector__scroll" }, gSwap.el, gEnh.el, gMask.el, gDet.el, gVideo.el, gOut.el),
    footer);

  const modelInfo = (key) => store.get().status?.models.find((m) => m.key === key);
  const dlNote = (key) => { const m = modelInfo(key); return m && !m.ready ? t("insp.download", { mb: m.size_mb }) : ""; };

  function blocker(s) {
    if (!s.online) return t("err.network");
    if ((s.status?.models || []).some((m) => m.required && !m.ready)) return t("act.models");
    if (!s.session.identity) return t("act.needSource");
    if (s.mode === "photo") {
      if (!s.session.photo) return t("act.needPhoto");
      if (!s.selected.length) return t("act.needFaces");
    }
    if (s.mode === "video") {
      if (!s.session.video) return t("act.needVideo");
      if (s.videoMode === "reference" && !s.session.reference) return t("act.needRef");
    }
    return "";
  }

  function renderAction(s) {
    const running = s.job?.state === "running";
    const block = blocker(s);
    let btn;
    if (s.mode === "photo") {
      const n = s.selected.length;
      btn = h("button", { type: "button", class: "btn btn--primary", disabled: !!block || running, onclick: A.swapPhoto },
        running ? icon("loader", 16, "spinner") : icon("scanFace", 16),
        running ? `${t("engine.busy")}…` : n > 1 ? `${t("act.swap").split(" ")[0]} ${facesLabel(n)}` : t("act.swap"));
    } else if (s.mode === "video") {
      btn = running && s.job.kind === "video"
        ? h("button", { type: "button", class: "btn btn--primary", onclick: A.stopJob }, icon("stop", 14), t("act.stop"))
        : h("button", { type: "button", class: "btn btn--primary", disabled: !!block || running, onclick: A.renderVideo }, icon("play", 14), t("act.render"));
    } else {
      const liveBlock = block === t("act.needPhoto") || block === t("act.needVideo") ? "" : block;
      btn = s.live.running
        ? h("button", { type: "button", class: "btn btn--primary", onclick: () => camera.stop() }, icon("stop", 14), t("live.stop"))
        : h("button", { type: "button", class: "btn btn--primary", disabled: !!liveBlock, onclick: () => camera.start() }, icon("webcam", 16), t("live.start"));
      replace(row, btn);
      replace(hint, liveBlock ? [icon("info", 12), liveBlock] : "");
      return;
    }
    replace(row, btn);
    if (block) replace(hint, icon("info", 12), block);
    else if (running && s.mode === "photo") replace(hint, "");
    else replace(hint, h("span", { class: "kbd" }, "Ctrl"), h("span", { class: "kbd" }, "Enter"));
  }

  let actionKey = "";
  function update(s, changed) {
    const st = s.settings;
    presetSeg.set(activePreset(st));
    if (changed.includes("settings") || !actionKey) {
      quality.set(st.boost);
      enhancer.set(st.enhancer || "none");
      strength.set(st.enhancer_strength); fidelity.set(st.codeformer_fidelity);
      parser.set(st.face_parser); occlusion.set(st.occlusion); keepMouth.set(st.keep_mouth); color.set(st.color_fix); blur.set(st.mask_blur);
      threshold.set(st.det_threshold); detSize.set(st.det_size); smoothing.set(st.smoothing); refThr.set(st.reference_threshold);
      watermark.set(st.watermark);
    }
    const live = s.mode === "live";
    const liveBoost = st.boost === 2 ? 2 : 1; // the server caps live mode the same way
    gSwap.setSummary(`${128 * (live ? liveBoost : st.boost)}px`);
    presetSeg.el.classList.toggle("field--disabled", live);
    quality.setDisabled({ 4: live });
    qualityNote.textContent = live ? t("insp.liveQuality") : t("insp.qualityNote");
    gEnh.setSummary(live || !st.enhancer ? t("insp.off") : enhancer.el.querySelector("select").selectedOptions[0]?.textContent || "");
    gDet.setSummary(`${fix2(st.det_threshold)} · ${st.det_size}`);
    gMask.setSummary([st.face_parser && "parser", st.occlusion && "occl."].filter(Boolean).join(" · "));

    gEnh.body.classList.toggle("field--disabled", live);
    strength.setDisabled(!st.enhancer); fidelity.el.hidden = st.enhancer !== "codeformer";
    enhNote.textContent = st.enhancer ? dlNote(ENH_MODEL[st.enhancer]) : "";
    enhNote.hidden = !enhNote.textContent;
    keepMouth.setDisabled(!st.face_parser);
    occlusion.setNote(st.occlusion && dlNote("xseg_1") ? dlNote("xseg_1") : t("insp.occlusionNote"));

    gVideo.el.hidden = s.mode !== "video";
    refThr.el.hidden = s.videoMode !== "reference";
    gOut.el.hidden = live;

    const k = JSON.stringify([s.mode, s.job?.state, s.job?.kind, blocker(s), s.selected.length, s.live.running, s.videoMode]);
    if (k !== actionKey) { actionKey = k; renderAction(s); }
  }

  return { el, update };
}
