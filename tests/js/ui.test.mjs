import assert from "node:assert/strict";
import test from "node:test";

globalThis.document = { documentElement: {} };

const { fmtBytes, fmtDims, fmtTime, isImage, isVideo } = await import("../../src/faceswap/web/js/dom.js");
const { facesLabel, setLang, t } = await import("../../src/faceswap/web/js/i18n.js");

test("fmtBytes picks a sensible unit", () => {
  assert.equal(fmtBytes(512), "512 B");
  assert.equal(fmtBytes(2048), "2 KB");
  assert.equal(fmtBytes(5.5 * 1024 ** 2), "5.5 MB");
  assert.equal(fmtBytes(3 * 1024 ** 3), "3.00 GB");
});

test("fmtTime is mm:ss.cc and tolerates bad input", () => {
  assert.equal(fmtTime(65.5), "01:05.50");
  assert.equal(fmtTime(9, false), "00:09");
  assert.equal(fmtTime(NaN), "00:00.00");
});

test("fmtDims is empty without both sides", () => {
  assert.equal(fmtDims(1920, 1080), "1920×1080");
  assert.equal(fmtDims(0, 1080), "");
});

test("file type sniffing falls back to the extension", () => {
  assert.ok(isImage({ type: "", name: "x.JPEG" }));
  assert.ok(isVideo({ type: "", name: "clip.mkv" }));
  assert.ok(!isImage({ type: "video/mp4", name: "clip.mp4" }));
});

test("Polish plural forms for faces", () => {
  setLang("pl");
  assert.equal(facesLabel(1), "1 twarz");
  assert.equal(facesLabel(3), "3 twarze");
  assert.equal(facesLabel(5), "5 twarzy");
  assert.equal(facesLabel(12), "12 twarzy");
  assert.equal(facesLabel(22), "22 twarze");
});

test("English strings and interpolation", () => {
  setLang("en");
  assert.equal(facesLabel(1), "1 face");
  assert.equal(facesLabel(2), "2 faces");
  assert.equal(t("source.count", { n: 3 }), "3 with a face");
  assert.equal(t("no.such.key"), "no.such.key");
});
