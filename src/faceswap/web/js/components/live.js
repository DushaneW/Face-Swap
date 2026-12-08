import { h } from "../dom.js";
import { store, setLive } from "../store.js";
import { toast, toastError } from "./toast.js";
import { t } from "../i18n.js";
import * as A from "../actions.js";
import { Recorder, snapshot, pickType } from "./recorder.js";

let stream = null;
let ws = null;
let devices = [];
let lastUrl = null;
let sentSeq = 0;
let doneSeq = 0;
let pendingMeta = null; // text frame that precedes each image
const sentAt = new Map(); // seq -> send time
const times = [];
const MAX_IN_FLIGHT = 1; // a second queued frame just waits a full pass
const CAPTURE_W = 720;

const video = h("video", { autoplay: true, muted: true, playsinline: true });
const output = h("img", { alt: "" });
const grab = document.createElement("canvas");
const recorder = new Recorder(output);

function liveSettings() {
  const s = store.get().settings;
  // 512px and the restoration models are too slow for a camera feed
  return { ...s, enhancer: null, boost: s.boost === 2 ? 2 : 1 };
}

async function refreshDevices() {
  try {
    devices = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput");
    store.set({ cameras: devices.length });
  } catch { devices = []; }
}

let encoding = false;
function sendFrame() {
  if (!ws || ws.readyState !== 1 || encoding || !video.videoWidth) return;
  if (sentSeq - doneSeq >= MAX_IN_FLIGHT || ws.bufferedAmount > 0) return;
  const w = Math.min(CAPTURE_W, video.videoWidth);
  const hgt = Math.round((video.videoHeight / video.videoWidth) * w);
  grab.width = w; grab.height = hgt;
  const ctx = grab.getContext("2d");
  if (store.get().live.mirror) ctx.setTransform(-1, 0, 0, 1, w, 0); else ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.drawImage(video, 0, 0, w, hgt);
  encoding = true;
  grab.toBlob((b) => {
    encoding = false;
    if (!b || ws?.readyState !== 1) return;
    sentSeq += 1;
    sentAt.set(sentSeq, performance.now());
    ws.send(b);
  }, "image/jpeg", 0.82);
}

function captureLoop() {
  if (!stream) return;
  sendFrame();
  if (video.requestVideoFrameCallback) video.requestVideoFrameCallback(captureLoop);
  else requestAnimationFrame(captureLoop);
}

function onMessage(ev) {
  if (typeof ev.data === "string") {
    const msg = JSON.parse(ev.data);
    if (msg.error) { stop(); toastError({ code: msg.error }); return; }
    pendingMeta = msg;
    return;
  }
  const meta = pendingMeta || {};
  pendingMeta = null;
  const seq = meta.seq || doneSeq + 1;
  // the server drops stale frames, so anything older is done too
  for (const k of sentAt.keys()) if (k < seq) sentAt.delete(k);
  doneSeq = Math.max(doneSeq, seq);
  if (seq < doneSeq) return;
  const now = performance.now();
  const latency = sentAt.has(seq) ? Math.round(now - sentAt.get(seq)) : 0;
  sentAt.delete(seq);
  times.push(now);
  while (times.length && now - times[0] > 1000) times.shift();
  setLive({ fps: times.length, latency, ms: meta.ms, faces: meta.faces });
  if (lastUrl) URL.revokeObjectURL(lastUrl);
  lastUrl = URL.createObjectURL(ev.data);
  output.src = lastUrl;
  sendFrame();
}

async function start() {
  if (!(await A.ensureConsent())) return;
  const id = store.get().live.deviceId;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { deviceId: id ? { exact: id } : undefined, width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    });
  } catch {
    toast({ kind: "error", title: t("live.denied"), body: t("live.deniedBody") });
    return;
  }
  video.srcObject = stream;
  await video.play().catch(() => {});
  await refreshDevices();
  ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/live`);
  ws.binaryType = "blob";
  sentSeq = 0; doneSeq = 0; sentAt.clear(); pendingMeta = null;
  ws.onopen = () => { ws.send(JSON.stringify({ settings: liveSettings() })); captureLoop(); };
  ws.onmessage = onMessage;
  ws.onclose = () => { if (store.get().live.running) stop(); };
  setLive({ running: true, fps: 0, ms: 0, faces: 0, latency: 0 });
}

function toggleRecording() {
  if (recorder.active) recorder.stop();
  else if (!output.naturalWidth) return; // nothing swapped yet, the model may still be warming up
  else if (!recorder.start()) { toast({ kind: "error", title: t("live.recordFailed") }); return; }
  setLive({ recording: recorder.active });
}

function stop() {
  recorder.stop();
  stream?.getTracks().forEach((tr) => tr.stop());
  stream = null;
  if (ws) { ws.onclose = null; ws.close(); ws = null; }
  sentAt.clear();
  output.removeAttribute("src");
  setLive({ running: false, recording: false, fps: 0, ms: 0, faces: 0, latency: 0 });
}

store.subscribe((s, changed) => {
  if (changed.includes("settings") && ws?.readyState === 1) ws.send(JSON.stringify({ settings: liveSettings() }));
  if (changed.includes("mode") && s.mode !== "live" && s.live.running) stop();
});

navigator.mediaDevices?.addEventListener?.("devicechange", refreshDevices);
refreshDevices();

export const camera = {
  start, stop,
  restart: async () => { stop(); await start(); },
  devices: () => devices,
  toggleRecording,
  canRecord: () => !!pickType(),
  recordedSeconds: () => recorder.elapsed(),
  snapshot: () => snapshot(output),
  video, output,
};
