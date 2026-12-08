import assert from "node:assert/strict";
import test from "node:test";

const { pickType, stamp } = await import("../../src/faceswap/web/js/components/recorder.js");

test("pickType prefers mp4 and falls back through webm", () => {
  assert.equal(pickType(() => true), "video/mp4;codecs=avc1");
  assert.equal(pickType((t) => t.startsWith("video/webm")), "video/webm;codecs=vp9");
  assert.equal(pickType((t) => t === "video/webm"), "video/webm");
  assert.equal(pickType(() => false), null);
});

test("pickType is null where MediaRecorder does not exist", () => {
  assert.equal(pickType(), null);
});

test("stamp sorts lexically by time", () => {
  assert.equal(stamp(new Date(2026, 0, 2, 3, 4, 5)), "20260102-030405");
  assert.ok(stamp(new Date(2026, 11, 31, 23, 59, 59)) > stamp(new Date(2026, 0, 1)));
});
