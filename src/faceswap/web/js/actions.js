import { api, follow } from "./api.js";
import { isImage, isVideo, storage } from "./dom.js";
import { store, setLive } from "./store.js";
import { toast, toastError } from "./components/toast.js";
import { t, facesLabel } from "./i18n.js";

export const hooks = { askConsent: async () => false };

const applySession = (session) => store.set({ session });

export async function refreshStatus() {
  try {
    const status = await api.status();
    store.set({ status, online: true, session: status.session });
    return status;
  } catch {
    store.set({ online: false });
    return null;
  }
}

export async function boot() {
  const status = await refreshStatus();
  if (status && !status.session.consent && storage.get("consent", false)) {
    await api.consent(true).then((r) => applySession({ ...store.get().session, consent: r.consent })).catch(() => {});
  }
  const { photo: p, video: v, photo_result: pr, video_result: vr } = store.get().session;
  if (p) store.set({ selected: p.faces.map((f) => f.index) });
  if (pr && pr.of === p?.url) store.set({ photoResult: pr });
  if (vr && vr.of === v?.url) store.set({ videoResult: vr });
  if (status?.downloading) trackModels(await api.job(status.downloading));
}

export async function ensureConsent() {
  if (store.get().session.consent) return true;
  const ok = await hooks.askConsent();
  if (!ok) return false;
  const r = await api.consent(true);
  storage.set("consent", true);
  applySession({ ...store.get().session, consent: r.consent });
  return r.consent;
}

const det = () => ({ threshold: store.get().settings.det_threshold, size: store.get().settings.det_size });

const requiredMissing = () => (store.get().status?.models || []).some((m) => m.required && !m.ready);

export async function addSources(files) {
  if (!files.length) return;
  store.set((s) => ({ uploads: { ...s.uploads, source: files.length } }));
  try {
    applySession(await api.addSources(files.slice(0, 10)));
    const added = store.get().session.sources.slice(-files.length);
    const failed = added.filter((s) => s.status !== "ok");
    if (failed.length === added.length && failed[0]?.status === "blocked") toastError({ code: "blocked" });
  } catch (e) { toastError(e); }
  finally { store.set((s) => ({ uploads: { ...s.uploads, source: 0 } })); }
}

export async function removeSource(id) {
  try { applySession(await api.removeSource(id)); } catch (e) { toastError(e); }
}

export async function clearSources() {
  try { applySession(await api.clearSources()); } catch (e) { toastError(e); }
}

// files dropped on the viewer or pasted: the target once a source face exists, otherwise the source
export function receiveFiles(files) {
  const s = store.get();
  const images = files.filter(isImage);
  const video = files.find(isVideo);
  if (s.mode === "video" && video) return setVideo(video);
  if (!images.length) return;
  if (s.mode === "photo" && (s.session.identity || s.uploads.source)) return setPhoto(images[0]);
  return addSources(images);
}

export async function setPhoto(file) {
  store.set((s) => ({ uploads: { ...s.uploads, photo: true } }));
  try {
    const session = await api.setPhoto(file, det());
    store.set({ session, selected: session.photo.faces.map((f) => f.index), photoResult: null, photoView: "compare" });
  } catch (e) { toastError(e); }
  finally { store.set((s) => ({ uploads: { ...s.uploads, photo: false } })); }
}

export async function clearPhoto() {
  try { applySession(await api.clearPhoto()); store.set({ selected: [], photoResult: null }); } catch (e) { toastError(e); }
}

export async function redetect() {
  if (!store.get().session.photo) return;
  try {
    const session = await api.redetect(det());
    store.set({ session, selected: session.photo.faces.map((f) => f.index) });
  } catch (e) { toastError(e); }
}

export function toggleFace(i) {
  const sel = new Set(store.get().selected);
  sel.has(i) ? sel.delete(i) : sel.add(i);
  store.set({ selected: [...sel].sort((a, b) => a - b) });
}

export const selectFaces = (all) =>
  store.set({ selected: all ? (store.get().session.photo?.faces || []).map((f) => f.index) : [] });

export async function setVideo(file) {
  store.set((s) => ({ uploads: { ...s.uploads, video: true } }));
  try {
    const session = await api.setVideo(file);
    store.set({ session, videoResult: null, videoView: "result", picking: false, pickFrame: null, startSeconds: 0, maxSeconds: 0 });
  } catch (e) { toastError(e); }
  finally { store.set((s) => ({ uploads: { ...s.uploads, video: false } })); }
}

export async function clearVideo() {
  try { applySession(await api.clearVideo()); store.set({ videoResult: null, picking: false, pickFrame: null }); }
  catch (e) { toastError(e); }
}

export async function startPicking() {
  store.set({ picking: true });
  await loadPickFrame(store.get().pickFrame?.t ?? store.get().session.reference?.t ?? 0);
}

export const stopPicking = () => store.set({ picking: false });

let frameReq = 0;
export async function loadPickFrame(tSec) {
  const id = ++frameReq;
  try {
    const frame = await api.videoFrame(tSec, det());
    if (id === frameReq) store.set({ pickFrame: frame });
  } catch (e) { toastError(e); }
}

export async function pickFace(index) {
  const f = store.get().pickFrame;
  if (!f) return;
  try {
    applySession(await api.setReference(f.t, index, det()));
    store.set({ picking: false, videoMode: "reference" });
  } catch (e) { toastError(e); }
}

const busy = () => store.get().job?.state === "running";

export async function swapPhoto() {
  const s = store.get();
  if (busy() || !s.session.photo || !s.selected.length || !s.session.identity) return;
  if (!(await ensureConsent())) return;
  const photoUrl = s.session.photo.url;
  try {
    const done = await follow(await api.swapPhoto(s.selected, s.settings), (job) => store.set({ job }));
    if (done.state === "done") {
      store.set({ photoResult: { ...done.result, of: photoUrl, elapsed: done.elapsed }, photoView: "compare" });
    } else if (done.state === "error") toastError({ code: done.error, detail: done.detail });
    refreshStatus();
  } catch (e) { toastError(e); store.set({ job: null }); }
}

export async function renderVideo() {
  const s = store.get();
  if (busy() || !s.session.video || !s.session.identity) return;
  if (!(await ensureConsent())) return;
  const videoUrl = s.session.video.url;
  try {
    const done = await follow(await api.renderVideo(s.videoMode, s.startSeconds, s.maxSeconds, s.settings), (job) => store.set({ job }), 400);
    if (done.result) {
      store.set({ videoResult: { ...done.result, of: videoUrl, elapsed: done.elapsed }, videoView: "result" });
      if (done.result.partial) toast({ title: t("status.cancelled"), body: t("status.doneVideo", { frames: done.result.frames, s: `${done.elapsed.toFixed(1)} s` }) });
    } else if (done.state === "error") toastError({ code: done.error, detail: done.detail });
    refreshStatus();
  } catch (e) { toastError(e); store.set({ job: null }); }
}

export async function stopJob() {
  const job = store.get().job;
  if (job?.state === "running") await api.cancel(job.id).catch(() => {});
}

export const modelsJob = { current: null };

async function trackModels(job) {
  try {
    const done = await follow(job, (j) => { modelsJob.current = j; store.set({ modelsJob: j }); }, 400);
    if (done.state === "error") toastError({ code: done.error });
  } finally {
    await refreshStatus();
    store.set({ modelsJob: null });
  }
}

export async function downloadModels(scope = "required") {
  try { await trackModels(await api.downloadModels(scope)); } catch (e) { toastError(e); }
}

export async function setDevice(device) {
  try {
    await api.setDevice(device);
    await refreshStatus();
    toast({ kind: "ok", title: device.toUpperCase(), timeout: 2500 });
  } catch (e) { toastError(e); await refreshStatus(); }
}

export function doneLabel(job) {
  if (!job) return "";
  if (job.kind === "photo") return t("status.donePhoto", { n: facesLabel(job.result?.faces ?? 0), ms: job.result?.ms ?? 0 });
  return t("status.doneVideo", { frames: job.result?.frames ?? 0, s: `${job.elapsed.toFixed(1)} s` });
}

export { requiredMissing, setLive };
