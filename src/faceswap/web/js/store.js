import { storage } from "./dom.js";

export const DEFAULT_SETTINGS = {
  boost: 2,
  enhancer: "gfpgan",
  enhancer_strength: 0.7,
  codeformer_fidelity: 0.7,
  face_parser: true,
  occlusion: false,
  color_fix: true,
  mask_blur: 0.3,
  det_threshold: 0.5,
  det_size: 640,
  smoothing: 0.6,
  reference_threshold: 0.35,
  watermark: true,
};

function createStore(initial) {
  let state = initial;
  const subs = new Set();
  return {
    get: () => state,
    set(patch) {
      const next = typeof patch === "function" ? patch(state) : patch;
      const changed = Object.keys(next).filter((k) => state[k] !== next[k]);
      if (!changed.length) return;
      state = { ...state, ...next };
      for (const fn of subs) fn(state, changed);
    },
    subscribe(fn) { subs.add(fn); return () => subs.delete(fn); },
  };
}

export const store = createStore({
  status: null,                    // /api/status payload (models, device, ...)
  online: true,
  mode: storage.get("mode", "photo"),
  session: { consent: false, sources: [], identity: 0, photo: null, video: null, reference: null },
  settings: { ...DEFAULT_SETTINGS, ...storage.get("settings", {}) },
  selected: [],                    // photo: selected face indices
  uploads: { source: 0, photo: false, video: false },
  job: null,                       // active job public payload
  photoResult: null,               // {url, w, h, faces, ms, filename, bytes, of}
  videoResult: null,               // {url, filename, bytes, frames, elapsed, of}
  photoView: "compare",
  videoView: "result",
  videoMode: storage.get("videoMode", "all"),
  startSeconds: 0,
  maxSeconds: 0,
  picking: false,                  // video: picking reference person
  pickFrame: null,                 // {t, image, faces}
  live: { running: false, fps: 0, ms: 0, faces: 0, deviceId: storage.get("camera", ""), mirror: storage.get("mirror", true), pip: false, recording: false },
  inspectorOpen: false,
});

store.subscribe((s, changed) => {
  if (changed.includes("settings")) storage.set("settings", s.settings);
  if (changed.includes("mode")) storage.set("mode", s.mode);
  if (changed.includes("videoMode")) storage.set("videoMode", s.videoMode);
});

export const setSetting = (key, value) => store.set((s) => ({ settings: { ...s.settings, [key]: value } }));
export const setLive = (patch) => store.set((s) => ({ live: { ...s.live, ...patch } }));
