import { h, replace, droppable, pickFiles, isImage, isVideo, fmtBytes, fmtDims, fmtTime } from "../dom.js";
import { icon } from "../icons.js";
import { t, facesLabel } from "../i18n.js";
import { store, setLive } from "../store.js";
import * as A from "../actions.js";
import { dropRow, segmented, slider, toggle, select } from "./controls.js";
import { camera } from "./live.js";

const IMG_ACCEPT = "image/*";
const VID_ACCEPT = "video/*,.mkv";

function fileRow({ thumb, name, meta, state, stateKind, wide, actions = [], pending }) {
  return h("div", { class: `file ${wide ? "file--wide" : ""} ${pending ? "file--pending" : ""}` },
    thumb ? h("img", { class: `file__thumb ${wide ? "file__thumb--wide" : ""}`, src: thumb, alt: "" })
      : h("span", { class: `file__thumb ${wide ? "file__thumb--wide" : ""}` }),
    h("div", { class: "file__body" },
      h("span", { class: "file__name ellipsis", title: name }, name),
      meta && h("span", { class: "file__meta ellipsis" }, meta),
      state && h("span", { class: `file__state ${stateKind ? `file__state--${stateKind}` : ""}` }, state)),
    h("div", { class: "file__actions" }, actions));
}

const actionBtn = (iconName, label, onclick) =>
  h("button", { type: "button", class: "icon-btn icon-btn--sm", "aria-label": label, title: label, onclick }, icon(iconName, 14));

function SourceSection() {
  const body = h("div", { class: "section__body" });
  const meta = h("span", { class: "section__meta" });
  const addBtn = actionBtn("plus", t("source.addMore"), () => browse());
  const el = h("section", { class: "section section--drop", "aria-labelledby": "src-title" },
    h("div", { class: "section__head" },
      h("h2", { class: "section__title", id: "src-title" }, h("span", { class: "section__step" }, "1"), t("source.title")),
      h("div", { style: { display: "flex", alignItems: "center", gap: "6px" } }, meta, addBtn)),
    body);

  const browse = async () => A.addSources(await pickFiles({ accept: IMG_ACCEPT, multiple: true }));
  droppable(el, (files) => A.addSources(files), isImage);

  const sourceState = (s) => ({
    ok: [t("file.ok"), ""], no_face: [t("file.no_face"), "warn"], unreadable: [t("file.unreadable"), "err"],
    blocked: [t("file.blocked"), "err"], models_missing: [t("file.models_missing"), "warn"], too_large: [t("file.too_large"), "err"],
  })[s.status] || ["", ""];

  function update(s) {
    const { sources, identity } = s.session;
    const pending = s.uploads.source;
    addBtn.hidden = !sources.length && !pending;
    meta.textContent = sources.length ? t("source.count", { n: identity }) : "";

    if (!sources.length && !pending) {
      replace(body, dropRow({ title: t("source.add"), hint: t("source.addHint"), iconName: "scanFace", onClick: browse }));
      return;
    }
    const rows = sources.map((src) => {
      const [state, kind] = sourceState(src);
      return fileRow({
        thumb: src.thumb || src.preview, name: src.name,
        meta: [fmtDims(src.w, src.h), fmtBytes(src.size)].filter(Boolean).join(" · "),
        state, stateKind: kind,
        actions: [actionBtn("x", t("file.remove"), () => A.removeSource(src.id))],
      });
    });
    for (let i = 0; i < pending; i++) rows.push(fileRow({ name: t("file.uploading"), pending: true }));
    const faces = sources.filter((x) => x.status === "ok");
    replace(body,
      h("div", { class: "files" }, rows),
      identity > 0 && h("div", { class: "identity" },
        h("span", { class: "identity__stack" }, faces.slice(0, 5).map((f) => h("img", { src: f.thumb, alt: "" }))),
        h("span", {}, identity === 1 ? t("source.identity1") : t("source.identity", { n: identity }))));
  }
  return { el, update, key: (s) => JSON.stringify([s.session.sources.map((x) => x.id + x.status), s.session.identity, s.uploads.source]) };
}

function PhotoTarget() {
  const body = h("div", { class: "section__body" });
  const el = h("section", { class: "section section--drop" },
    h("div", { class: "section__head" },
      h("h2", { class: "section__title" }, h("span", { class: "section__step" }, "2"), t("target.title"))),
    body);
  const browse = async () => { const [f] = await pickFiles({ accept: IMG_ACCEPT }); if (f) A.setPhoto(f); };
  droppable(el, ([f]) => A.setPhoto(f), isImage);

  function update(s) {
    const p = s.session.photo;
    if (s.uploads.photo) { replace(body, h("div", { class: "files" }, fileRow({ name: t("file.uploading"), pending: true }))); return; }
    if (!p) { replace(body, dropRow({ title: t("photo.add"), hint: t("photo.addHint"), iconName: "image", onClick: browse })); return; }

    const sel = new Set(s.selected);
    const chips = p.faces.map((f) => h("button", {
      type: "button", class: "face", "aria-pressed": String(sel.has(f.index)),
      "aria-label": `#${f.index + 1}`, onclick: () => A.toggleFace(f.index),
    }, h("img", { src: f.thumb, alt: "" }), h("span", { class: "face__num" }, f.index + 1)));

    replace(body,
      h("div", { class: "files" }, fileRow({
        thumb: p.url, name: p.name,
        meta: [fmtDims(p.w, p.h), fmtBytes(p.size), facesLabel(p.faces.length)].join(" · "),
        actions: [actionBtn("replace", t("file.replace"), browse), actionBtn("x", t("file.remove"), A.clearPhoto)],
      })),
      h("div", { class: "field" },
        h("div", { class: "faces__bar" },
          h("span", { class: "field__label" }, t("faces.title"), "  ",
            h("span", { class: "mono faint" }, t("faces.count", { sel: sel.size, n: p.faces.length }))),
          p.faces.length > 1 && h("span", { style: { display: "flex", gap: "10px" } },
            h("button", { type: "button", class: "link-btn", disabled: sel.size === p.faces.length, onclick: () => A.selectFaces(true) }, t("faces.all")),
            h("button", { type: "button", class: "link-btn", disabled: !sel.size, onclick: () => A.selectFaces(false) }, t("faces.none")))),
        p.faces.length
          ? h("div", { class: "faces" }, chips)
          : h("span", { class: "field__note" }, t("faces.empty")),
        p.faces.length > 1 && h("span", { class: "field__note" }, t("faces.hint"))));
  }
  return { el, update, key: (s) => JSON.stringify([s.session.photo?.url, s.session.photo?.faces.length, s.selected, s.uploads.photo]) };
}

function VideoTarget() {
  const body = h("div", { class: "section__body" });
  const el = h("section", { class: "section section--drop" },
    h("div", { class: "section__head" },
      h("h2", { class: "section__title" }, h("span", { class: "section__step" }, "2"), t("target.title"))),
    body);
  const browse = async () => { const [f] = await pickFiles({ accept: VID_ACCEPT }); if (f) A.setVideo(f); };
  droppable(el, ([f]) => A.setVideo(f), isVideo);

  function update(s) {
    const v = s.session.video;
    if (s.uploads.video) { replace(body, h("div", { class: "files" }, fileRow({ name: t("file.uploading"), pending: true, wide: true }))); return; }
    if (!v) { replace(body, dropRow({ title: t("video.add"), hint: t("video.addHint"), iconName: "video", onClick: browse })); return; }

    const who = segmented({
      block: true, label: t("video.who"), value: s.videoMode,
      options: [
        { value: "all", label: t("video.mode.all") },
        { value: "largest", label: t("video.mode.largest") },
        { value: "reference", label: t("video.mode.reference") },
      ],
      onChange: (m) => { store.set({ videoMode: m }); if (m === "reference" && !store.get().session.reference) A.startPicking(); },
    });

    const ref = s.session.reference;
    const refBlock = s.videoMode === "reference" && (ref
      ? h("div", { class: "files" }, fileRow({
          thumb: ref.thumb, name: t("video.refSet", { t: fmtTime(ref.t) }), meta: `#${ref.index + 1}`,
          actions: [actionBtn("crosshair", t("video.pickAgain"), A.startPicking)],
        }))
      : h("button", { type: "button", class: "btn btn--block", "aria-pressed": String(s.picking), onclick: A.startPicking },
          icon("crosshair", 14), t("video.pick")));

    const dur = Math.max(1, Math.floor(v.duration));
    const start = Math.min(s.startSeconds, dur - 1);
    const left = dur - start;
    const startSlider = slider({
      label: t("video.start"), min: 0, max: dur - 1, step: 1, value: start,
      format: (x) => fmtTime(x, false),
      onChange: (x) => store.set({ startSeconds: x, maxSeconds: 0 }),
    });
    const lengthSlider = slider({
      label: t("video.length"), min: 1, max: left, step: 1, value: s.maxSeconds ? Math.min(s.maxSeconds, left) : left,
      format: (x) => (x >= left ? t("video.toEnd") : fmtTime(x, false)),
      onChange: (x) => store.set({ maxSeconds: x >= left ? 0 : x }),
    });

    replace(body,
      h("div", { class: "files" }, fileRow({
        thumb: v.poster, wide: true, name: v.name,
        meta: [fmtTime(v.duration), fmtDims(v.w, v.h), t("video.fps", { n: Math.round(v.fps) }), fmtBytes(v.size)].join(" · "),
        actions: [actionBtn("replace", t("file.replace"), browse), actionBtn("x", t("file.remove"), A.clearVideo)],
      })),
      h("div", { class: "field" }, h("span", { class: "field__label" }, t("video.who")), who.el),
      refBlock,
      s.videoMode === "reference" && s.picking && h("span", { class: "field__note" }, t("video.pickHint")),
      startSlider.el, lengthSlider.el);
  }
  return {
    el, update,
    key: (s) => JSON.stringify([s.session.video?.url, s.uploads.video, s.videoMode, s.session.reference, s.picking, s.startSeconds]),
  };
}

function LiveInput() {
  const body = h("div", { class: "section__body" });
  const el = h("section", { class: "section" },
    h("div", { class: "section__head" },
      h("h2", { class: "section__title" }, h("span", { class: "section__step" }, "2"), t("live.camera"))),
    body);

  function update(s) {
    const cams = camera.devices();
    const sel = select({
      label: null,
      options: [{ value: "", label: t("live.cameraDefault") }, ...cams.map((d, i) => ({ value: d.deviceId, label: d.label || `${t("live.camera")} ${i + 1}` }))],
      value: s.live.deviceId,
      onChange: (id) => { setLive({ deviceId: id }); try { localStorage.setItem("faceswap.camera", JSON.stringify(id)); } catch { /* */ } if (store.get().live.running) camera.restart(); },
    });
    const mirror = toggle({ label: t("live.mirror"), value: s.live.mirror, onChange: (v) => { setLive({ mirror: v }); try { localStorage.setItem("faceswap.mirror", JSON.stringify(v)); } catch { /* */ } } });
    const pip = toggle({ label: t("live.pip"), value: s.live.pip, onChange: (v) => setLive({ pip: v }) });
    replace(body, sel.el, mirror.el, pip.el, h("span", { class: "field__note" }, t("live.note")));
  }
  return { el, update, key: (s) => JSON.stringify([s.live.deviceId, s.live.mirror, s.live.pip, camera.devices().length]) };
}

export function Rail() {
  const source = SourceSection();
  const targets = { photo: PhotoTarget(), video: VideoTarget(), live: LiveInput() };
  const slot = h("div");
  const el = h("aside", { class: "rail", "aria-label": t("source.title") }, h("div", { class: "rail__scroll" }, source.el, slot));
  const keys = new Map();
  let mode;

  function update(s) {
    const ks = source.key(s);
    if (keys.get("source") !== ks) { keys.set("source", ks); source.update(s); }
    const target = targets[s.mode];
    if (mode !== s.mode) { mode = s.mode; replace(slot, target.el); keys.delete(s.mode); }
    const kt = target.key(s);
    if (keys.get(s.mode) !== kt) { keys.set(s.mode, kt); target.update(s); }
  }
  return { el, update };
}
