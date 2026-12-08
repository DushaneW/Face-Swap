import { h, replace, droppable, pickFiles, isImage, isVideo, fmtBytes, fmtDims, fmtTime, debounce } from "../dom.js";
import { icon } from "../icons.js";
import { t, facesLabel } from "../i18n.js";
import { store } from "../store.js";
import * as A from "../actions.js";
import { segmented } from "./controls.js";
import { camera } from "./live.js";

// wheel zooms around the cursor, drag pans, double click resets
function zoomable(el) {
  let scale = 1, x = 0, y = 0;
  const apply = () => {
    el.style.transform = scale === 1 ? "" : `translate(${x}px, ${y}px) scale(${scale})`;
    el.classList.toggle("frame--zoomed", scale > 1);
  };
  el.style.transformOrigin = "0 0";
  el.addEventListener("wheel", (e) => {
    e.preventDefault();
    const r = el.getBoundingClientRect();
    const px = (e.clientX - r.left) / scale, py = (e.clientY - r.top) / scale; // point under the cursor
    const next = Math.min(8, Math.max(1, scale * Math.exp(-e.deltaY * 0.0015)));
    x += px * (scale - next);
    y += py * (scale - next);
    scale = next;
    if (scale === 1) x = y = 0;
    apply();
  }, { passive: false });
  el.addEventListener("pointerdown", (e) => {
    if (scale === 1 || e.button !== 0 || e.target.closest(".mark, .compare__handle")) return;
    const start = { px: e.clientX, py: e.clientY, x, y };
    el.setPointerCapture(e.pointerId);
    const move = (ev) => { x = start.x + ev.clientX - start.px; y = start.y + ev.clientY - start.py; apply(); };
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerup", () => el.removeEventListener("pointermove", move), { once: true });
  });
  el.addEventListener("dblclick", () => { scale = 1; x = y = 0; apply(); });
}

function frame(w, h_, ...children) {
  const r = w && h_ ? w / h_ : 16 / 9;
  return h("div", {
    class: "frame frame--enter",
    style: { aspectRatio: `${w || 16} / ${h_ || 9}`, width: `min(100cqw, calc(100cqh * ${r}))` },
  }, children);
}

function marks(faces, { selected = [], onPick, mode = "select" }) {
  const sel = new Set(selected);
  return h("div", { class: `marks ${!onPick ? "marks--readonly" : ""} ${mode === "pick" ? "marks--pick" : ""}` },
    faces.map((f) => {
      const [x, y, w, hh] = f.box;
      const btn = h("button", {
        type: "button", class: "mark", tabindex: onPick ? "0" : "-1", disabled: !onPick,
        "aria-pressed": String(mode === "pick" ? false : sel.has(f.index)),
        "aria-label": `#${f.index + 1}`,
        style: { left: `${x * 100}%`, top: `${y * 100}%`, width: `${w * 100}%`, height: `${hh * 100}%` },
        onclick: onPick ? () => onPick(f.index) : undefined,
      }, ["tl", "tr", "bl", "br"].map((c) => h("span", { class: `mark__c mark__c--${c}` })),
        h("span", { class: "mark__num" }, String(f.index + 1)));
      return btn;
    }));
}

function compare(before, after, { video = false } = {}) {
  let split = 50;
  const handle = h("button", {
    type: "button", class: `compare__handle ${video ? "compare__handle--video" : ""}`, role: "slider",
    "aria-label": t("view.compare"), "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": "50",
  }, h("span", { class: "compare__grip" }, icon("grip", 14)));
  const afterLayer = h("div", { class: "frame__layer compare__after" }, after);
  const root = h("div", { class: "frame__layer" },
    h("div", { class: "frame__layer" }, before), afterLayer, handle,
    h("span", { class: "frame__label frame__label--l" }, t("view.original")),
    h("span", { class: "frame__label frame__label--r" }, t("view.result")));
  const set = (v) => {
    split = Math.max(0, Math.min(100, v));
    root.style.setProperty("--split", `${split}%`);
    handle.setAttribute("aria-valuenow", String(Math.round(split)));
  };
  set(50);
  const fromEvent = (e) => { const r = root.getBoundingClientRect(); set(((e.clientX - r.left) / r.width) * 100); };
  handle.addEventListener("pointerdown", (e) => {
    handle.setPointerCapture(e.pointerId);
    const move = (ev) => fromEvent(ev);
    const up = () => { handle.removeEventListener("pointermove", move); handle.removeEventListener("pointerup", up); };
    handle.addEventListener("pointermove", move);
    handle.addEventListener("pointerup", up);
  });
  if (!video) root.addEventListener("click", (e) => { if (e.target === root || e.target.closest(".frame__layer") === afterLayer || e.target.tagName === "IMG") fromEvent(e); });
  handle.addEventListener("keydown", (e) => {
    const step = e.shiftKey ? 10 : 2;
    if (e.key === "ArrowLeft") { set(split - step); e.preventDefault(); }
    if (e.key === "ArrowRight") { set(split + step); e.preventDefault(); }
    if (e.key === "Home") set(0);
    if (e.key === "End") set(100);
  });
  return root;
}

function syncVideos(main, follower) {
  const sync = () => { if (Math.abs(follower.currentTime - main.currentTime) > 0.08) follower.currentTime = main.currentTime; };
  main.addEventListener("play", () => { sync(); follower.play().catch(() => {}); });
  main.addEventListener("pause", () => { follower.pause(); sync(); });
  main.addEventListener("seeked", sync);
  main.addEventListener("timeupdate", sync);
  main.addEventListener("ratechange", () => { follower.playbackRate = main.playbackRate; });
}

function guide(title, steps, action) {
  const current = steps.findIndex((s) => !s.done);
  return h("div", { class: "guide" },
    h("div", {}, h("h2", { class: "guide__title" }, title), h("p", { class: "guide__lead" }, t("guide.lead"))),
    h("ol", { class: "steps" }, steps.map((s, i) => h("li", { class: `step ${s.done ? "step--done" : i === current ? "step--current" : ""}` },
      h("span", { class: "step__mark" }, s.done ? icon("check", 11) : String(i + 1)),
      h("span", {}, s.label),
      i === current && s.action ? s.action : h("span")))),
    action);
}

const browseBtn = (accept, fn, many = false) => h("button", {
  type: "button", class: "btn",
  onclick: async () => { const files = await pickFiles({ accept, multiple: many }); if (files.length) fn(many ? files : files[0]); },
}, icon("upload", 14), t("guide.browse"));

const downloadLink = (r) => h("a", { class: "btn", href: r.url, download: r.filename, title: r.filename }, icon("download", 14), t("view.download"));

export function Stage() {
  const notice = h("div");
  const toolbar = h("div", { class: "toolbar" });
  const canvas = h("div", { class: "canvas", style: { containerType: "size" } });
  const scrub = h("div", { class: "scrub", hidden: true });
  const progress = h("div", { class: "progress", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100" },
    h("div", { class: "progress__bar" }));
  const stateEl = h("div", { class: "statusbar__state", role: "status", "aria-live": "polite" });
  const stats = h("div", { class: "statusbar__stats" });
  const statusbar = h("div", { class: "statusbar" }, progress, h("div", { class: "statusbar__row" }, stateEl, stats));
  const el = h("main", { class: "stage" }, notice, toolbar, canvas, scrub, statusbar);

  droppable(canvas, A.receiveFiles, (f) => isImage(f) || isVideo(f));

  let previewImg = null;
  let lastPreviewSeq = -1;
  const keys = {};
  const changedKey = (name, k) => { if (keys[name] === k) return false; keys[name] = k; return true; };

  function renderNotice(s) {
    const missing = (s.status?.models || []).filter((m) => m.required && !m.ready);
    const job = s.modelsJob;
    if (!missing.length && !job) { replace(notice); return; }
    const mb = missing.reduce((a, m) => a + m.size_mb, 0);
    replace(notice, h("div", { class: "notice", role: "status" },
      icon("box", 16),
      h("span", { class: "notice__text" }, job ? t("models.downloading", { name: job.detail || "…" }) : t("models.missing", { mb })),
      job ? h("div", { class: "progress" }, h("div", { class: "progress__bar", style: { width: `${(job.progress || 0) * 100}%` } }))
        : h("button", { type: "button", class: "btn", onclick: () => A.downloadModels("required") }, icon("download", 14), t("models.download"))));
  }

  function photoToolbar(s) {
    const p = s.session.photo;
    const r = s.photoResult && s.photoResult.of === p?.url ? s.photoResult : null;
    const view = segmented({
      label: "View", value: r ? s.photoView : "original",
      options: [
        { value: "original", label: t("view.original") },
        { value: "compare", label: t("view.compare"), disabled: !r },
        { value: "result", label: t("view.result"), disabled: !r },
      ],
      onChange: (v) => store.set({ photoView: v }),
    });
    replace(toolbar,
      h("div", { class: "toolbar__title" },
        h("span", { class: "toolbar__name ellipsis" }, p ? p.name : t("mode.photo")),
        p && h("span", { class: "toolbar__meta" }, fmtDims(p.w, p.h))),
      p && h("div", { class: "toolbar__tools" }, view.el, r && downloadLink(r)));
  }

  function photoCanvas(s) {
    const p = s.session.photo;
    if (!p) {
      const sourceDone = s.session.identity > 0;
      replace(canvas, guide(t("guide.photo.title"), [
        { label: t("guide.step.source"), done: sourceDone, action: browseBtn("image/*", A.addSources, true) },
        { label: t("guide.step.photo"), done: false, action: browseBtn("image/*", A.setPhoto) },
        { label: t("guide.step.swap"), done: false },
      ]));
      return;
    }
    const r = s.photoResult && s.photoResult.of === p.url ? s.photoResult : null;
    const running = s.job?.state === "running" && s.job.kind === "photo";
    const view = r ? s.photoView : "original";
    let content;
    if (view === "compare") {
      content = compare(h("img", { src: p.url, alt: t("view.original") }), h("img", { src: r.url, alt: t("view.result") }));
    } else if (view === "result") {
      content = [h("img", { src: r.url, alt: t("view.result") }), h("span", { class: "frame__label frame__label--l" }, t("view.result"))];
    } else {
      content = [h("img", { src: p.url, alt: t("view.original") }),
        marks(p.faces, { selected: s.selected, onPick: running ? null : A.toggleFace })];
    }
    const f = frame(p.w, p.h, content,
      running && h("div", { class: "veil" }, h("div", { class: "veil__box" }, icon("loader", 16, "spinner"), t(stageKey(s.job), { name: s.job.detail }))));
    replace(canvas, f);
    zoomable(f);
  }

  function videoToolbar(s) {
    const v = s.session.video;
    const r = s.videoResult && s.videoResult.of === v?.url ? s.videoResult : null;
    if (s.picking && v) {
      replace(toolbar,
        h("div", { class: "toolbar__title" }, h("span", { class: "toolbar__name" }, t("video.pick")),
          h("span", { class: "toolbar__meta" }, t("video.pickHint"))),
        h("div", { class: "toolbar__tools" }, h("button", { type: "button", class: "btn", onclick: A.stopPicking }, t("consent.cancel"))));
      return;
    }
    const view = segmented({
      label: "View", value: r ? s.videoView : "original",
      options: [
        { value: "original", label: t("view.original") },
        { value: "compare", label: t("view.compare"), disabled: !r },
        { value: "result", label: t("view.result"), disabled: !r },
      ],
      onChange: (x) => store.set({ videoView: x }),
    });
    replace(toolbar,
      h("div", { class: "toolbar__title" },
        h("span", { class: "toolbar__name ellipsis" }, v ? v.name : t("mode.video")),
        v && h("span", { class: "toolbar__meta" }, `${fmtTime(v.duration)} · ${fmtDims(v.w, v.h)}`)),
      v && h("div", { class: "toolbar__tools" }, view.el, r && downloadLink(r)));
  }

  function videoCanvas(s) {
    const v = s.session.video;
    scrub.hidden = true;
    if (!v) {
      replace(canvas, guide(t("guide.video.title"), [
        { label: t("guide.step.source"), done: s.session.identity > 0, action: browseBtn("image/*", A.addSources, true) },
        { label: t("guide.step.video"), done: false, action: browseBtn("video/*,.mkv", A.setVideo) },
        { label: t("guide.step.render"), done: false },
      ]));
      return;
    }
    if (s.picking) {
      const f = s.pickFrame;
      replace(canvas, f
        ? frame(v.w, v.h, h("img", { src: f.image, alt: "" }), marks(f.faces, { onPick: A.pickFace, mode: "pick" }))
        : frame(v.w, v.h, h("div", { class: "veil" }, h("div", { class: "veil__box" }, icon("loader", 16, "spinner"), t("status.detecting")))));
      renderScrub(s);
      return;
    }
    const running = s.job?.state === "running" && s.job.kind === "video";
    if (running) {
      previewImg = h("img", { alt: "" });
      lastPreviewSeq = -1;
      replace(canvas, frame(v.w, v.h, h("img", { src: v.poster, alt: "", style: { position: "absolute", inset: 0, opacity: 0.35 } }), previewImg,
        h("span", { class: "frame__label frame__label--l" }, t("view.result"))));
      return;
    }
    previewImg = null;
    const r = s.videoResult && s.videoResult.of === v.url ? s.videoResult : null;
    const view = r ? s.videoView : "original";
    if (view === "compare") {
      const orig = h("video", { src: v.url, muted: true, playsinline: true, preload: "auto" });
      const res = h("video", { src: r.url, playsinline: true, preload: "auto" });
      syncVideos(res, orig);
      replace(canvas, frame(v.w, v.h, compare(orig, res)));
      transport(res);
    } else {
      const src = view === "result" ? r.url : v.url;
      replace(canvas, frame(v.w, v.h, h("video", { src, controls: true, playsinline: true, preload: "metadata", poster: view === "original" ? v.poster : undefined }),
        h("span", { class: "frame__label frame__label--l" }, view === "result" ? t("view.result") : t("view.original"))));
    }
  }

  // native controls would be cut off by the compare split
  function transport(video) {
    const play = h("button", { type: "button", class: "icon-btn", "aria-label": "Play" }, icon("play", 14));
    const time = h("span", { class: "scrub__time" }, "00:00.00");
    const input = h("input", { type: "range", class: "slider", min: 0, max: 1, step: 0.01, value: 0, "aria-label": t("video.range") });
    const fill = () => input.style.setProperty("--fill", `${video.duration ? (video.currentTime / video.duration) * 100 : 0}%`);
    const sync = () => {
      input.max = video.duration || 1;
      input.value = video.currentTime;
      time.textContent = `${fmtTime(video.currentTime)} / ${fmtTime(video.duration || 0)}`;
      fill();
    };
    const setIcon = () => replace(play, icon(video.paused ? "play" : "stop", 14));
    play.addEventListener("click", () => (video.paused ? video.play() : video.pause()));
    input.addEventListener("input", () => { video.currentTime = +input.value; });
    ["timeupdate", "loadedmetadata", "seeked"].forEach((e) => video.addEventListener(e, sync));
    ["play", "pause", "ended"].forEach((e) => video.addEventListener(e, setIcon));
    replace(scrub, play, input, time);
    scrub.hidden = false;
  }

  const loadFrame = debounce((x) => A.loadPickFrame(x), 120);
  function renderScrub(s) {
    const v = s.session.video;
    const tNow = s.pickFrame?.t ?? 0;
    const time = h("span", { class: "scrub__time" }, `${fmtTime(tNow)} / ${fmtTime(v.duration)}`);
    const input = h("input", { type: "range", class: "slider", min: 0, max: v.duration, step: 0.04, value: tNow, "aria-label": t("video.range") });
    const fill = () => input.style.setProperty("--fill", `${(input.value / v.duration) * 100}%`);
    fill();
    input.addEventListener("input", () => { fill(); time.textContent = `${fmtTime(+input.value)} / ${fmtTime(v.duration)}`; loadFrame(+input.value); });
    replace(scrub, icon("crosshair", 14), input, time);
    scrub.hidden = false;
  }

  function liveToolbar(s) {
    const rec = s.live.recording;
    const tools = s.live.running && [
      h("button", { type: "button", class: "btn", onclick: () => camera.snapshot() }, icon("camera", 14), t("live.snapshot")),
      camera.canRecord() && h("button", {
        type: "button", class: rec ? "btn btn--danger" : "btn", "aria-pressed": String(rec),
        title: t("live.recordHint"), onclick: () => camera.toggleRecording(),
      }, rec ? icon("stop", 14) : icon("record", 14, "icon--rec"), t(rec ? "live.recordStop" : "live.record")),
    ];
    replace(toolbar,
      h("div", { class: "toolbar__title" }, h("span", { class: "toolbar__name" }, s.live.running ? t("live.running") : t("live.idle"))),
      h("div", { class: "toolbar__tools" }, tools));
  }

  function liveCanvas(s) {
    if (!s.live.running) {
      replace(canvas, guide(t("guide.live.title"), [
        { label: t("guide.step.source"), done: s.session.identity > 0, action: browseBtn("image/*", A.addSources, true) },
        { label: t("guide.step.camera"), done: false },
      ]));
      return;
    }
    const vw = camera.video.videoWidth || 16, vh = camera.video.videoHeight || 9;
    camera.video.classList.toggle("mirror", s.live.mirror);
    replace(canvas, frame(vw, vh, camera.output,
      s.live.pip && h("div", { class: "live-pip" }, camera.video),
      h("span", { class: "frame__label frame__label--l" }, t("view.result"))));
    if (!s.live.pip) camera.video.remove();
  }

  function stageKey(job) {
    return { models: "status.models", processing: job?.kind === "video" ? "status.rendering" : "status.processing", encoding: "status.encoding" }[job?.stage] || "status.processing";
  }

  function renderStatus(s) {
    const bar = progress.firstElementChild;
    const job = s.job && s.job.kind === s.mode ? s.job : null;
    let dot = "dot--ok", text = t("status.ready"), pct = 0, indet = false;
    const st = [];

    if (!s.online) { dot = "dot--error"; text = t("err.network"); }
    else if (s.uploads.photo || s.uploads.video || s.uploads.source) { dot = "dot--busy"; text = t("status.uploading"); indet = true; }
    else if (job?.state === "running") {
      dot = "dot--busy";
      text = t(stageKey(job), { name: job.detail });
      pct = job.progress;
      indet = job.stage === "encoding" || (job.kind === "photo" && job.stage !== "models");
      if (job.kind === "video" && job.stage === "processing") {
        text += ` · ${Math.round(pct * 100)}%`;
        if (job.detail) st.push([t("stat.speed"), t("video.fps", { n: job.detail })]);
      }
    } else if (job?.state === "done") { text = A.doneLabel(job); }
    else if (job?.state === "cancelled") { text = t("status.cancelled"); }
    else if (job?.state === "error") { dot = "dot--error"; text = t("status.failed"); }

    if (s.mode === "photo" && s.session.photo) {
      st.push([t("stat.faces"), String(s.session.photo.faces.length)]);
      const r = s.photoResult && s.photoResult.of === s.session.photo.url ? s.photoResult : null;
      if (r) st.push(["png", fmtBytes(r.bytes)]);
    }
    if (s.mode === "video" && s.session.video) {
      const r = s.videoResult && s.videoResult.of === s.session.video.url ? s.videoResult : null;
      if (r) st.push([t("stat.frames"), String(r.frames)], ["mp4", fmtBytes(r.bytes)], [t("stat.encoder"), r.encoder]);
    }
    if (s.mode === "live" && s.live.running) {
      dot = "dot--busy"; text = t("live.running");
      st.push(["fps", String(s.live.fps)], [t("stat.latency"), `${s.live.latency || 0} ms`], [t("stat.faces"), String(s.live.faces)]);
      if (s.live.recording) st.push([t("stat.rec"), fmtTime(camera.recordedSeconds(), false)]);
    }

    replace(stateEl, h("span", { class: `dot ${dot}` }), h("span", { class: "ellipsis" }, text));
    replace(stats, st.map(([k, v]) => h("span", {}, `${k} `, h("b", {}, v))));
    progress.classList.toggle("progress--indeterminate", indet);
    bar.style.width = indet ? "" : `${Math.round(pct * 100)}%`;
    if (indet) progress.removeAttribute("aria-valuenow");
    else progress.setAttribute("aria-valuenow", String(Math.round(pct * 100)));
    progress.style.visibility = indet || pct > 0 && job?.state === "running" ? "visible" : "hidden";
  }

  function update(s) {
    if (changedKey("notice", JSON.stringify([(s.status?.models || []).map((m) => m.ready), s.modelsJob?.detail, Math.round((s.modelsJob?.progress || 0) * 50)]))) renderNotice(s);
    const jobRun = s.job?.state === "running" ? `${s.job.kind}:${s.job.stage}` : s.job?.state;

    if (s.mode === "photo") {
      const p = s.session.photo;
      const rr = s.photoResult?.of === p?.url ? s.photoResult?.url : null;
      if (changedKey("toolbar", JSON.stringify(["photo", p?.url, rr, s.photoView]))) photoToolbar(s);
      if (changedKey("canvas", JSON.stringify(["photo", p?.url, p?.faces.length, s.selected, rr, s.photoView, jobRun, s.job?.detail, s.session.identity > 0]))) photoCanvas(s);
      scrub.hidden = true;
    } else if (s.mode === "video") {
      const v = s.session.video;
      const rr = s.videoResult?.of === v?.url ? s.videoResult?.url : null;
      if (changedKey("toolbar", JSON.stringify(["video", v?.url, rr, s.videoView, s.picking]))) videoToolbar(s);
      if (changedKey("canvas", JSON.stringify(["video", v?.url, rr, s.videoView, s.picking, s.pickFrame?.t, s.pickFrame?.faces.length, s.job?.state === "running" && s.job.kind === "video", s.session.identity > 0]))) videoCanvas(s);
      if (previewImg && s.job?.preview !== lastPreviewSeq && s.job?.preview > 0) {
        lastPreviewSeq = s.job.preview;
        previewImg.src = `/api/jobs/${s.job.id}/preview?seq=${lastPreviewSeq}`;
      }
    } else {
      scrub.hidden = true;
      if (changedKey("toolbar", JSON.stringify(["live", s.live.running, s.live.recording]))) liveToolbar(s);
      if (changedKey("canvas", JSON.stringify(["live", s.live.running, s.live.pip, s.live.mirror, s.session.identity > 0, camera.video.videoWidth]))) liveCanvas(s);
    }
    renderStatus(s);
  }

  return { el, update };
}

export { facesLabel };
