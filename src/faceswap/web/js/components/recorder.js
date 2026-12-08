// Records and snapshots the swapped live feed. Frames arrive as JPEGs at a
// variable rate, so they are painted onto a canvas whose capture stream emits
// a video frame per paint; the recording then has the real cadence of the feed.

const TYPES = ["video/mp4;codecs=avc1", "video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"];
const BITRATE = 6_000_000;

export function pickType(supported = (t) => globalThis.MediaRecorder?.isTypeSupported(t)) {
  return TYPES.find((t) => supported(t)) || null;
}

export function stamp(d = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
}

export function saveBlob(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.append(a);
  a.click();
  a.remove();
  // revoking right away cancels the download in some browsers
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export function snapshot(img) {
  if (!img.naturalWidth) return Promise.resolve(false);
  const c = Object.assign(document.createElement("canvas"), { width: img.naturalWidth, height: img.naturalHeight });
  c.getContext("2d").drawImage(img, 0, 0);
  return new Promise((resolve) => c.toBlob((b) => {
    if (b) saveBlob(b, `faceswap-${stamp()}.png`);
    resolve(!!b);
  }, "image/png"));
}

export class Recorder {
  constructor(img) {
    this.img = img;
    this.canvas = document.createElement("canvas");
    this.media = null;
    this.startedAt = 0;
    img.addEventListener("load", () => this.paint());
  }

  get active() { return this.media?.state === "recording"; }

  paint() {
    if (!this.active) return;
    this.canvas.getContext("2d").drawImage(this.img, 0, 0, this.canvas.width, this.canvas.height);
  }

  start() {
    const type = pickType();
    if (!type) return false;
    // the recording keeps the size of the first frame; later frames are scaled into it
    this.canvas.width = this.img.naturalWidth;
    this.canvas.height = this.img.naturalHeight;
    this.canvas.getContext("2d").drawImage(this.img, 0, 0);
    const chunks = [];
    const media = new MediaRecorder(this.canvas.captureStream(), { mimeType: type, videoBitsPerSecond: BITRATE });
    media.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    media.onstop = () => {
      if (chunks.length) saveBlob(new Blob(chunks, { type }), `faceswap-live-${stamp()}.${type.startsWith("video/mp4") ? "mp4" : "webm"}`);
    };
    media.start(1000);
    this.media = media;
    this.startedAt = performance.now();
    return true;
  }

  stop() {
    if (this.active) this.media.stop();
    this.media = null;
    this.startedAt = 0;
  }

  elapsed() {
    return this.startedAt ? (performance.now() - this.startedAt) / 1000 : 0;
  }
}
