# Architecture

## Layers

```mermaid
flowchart TB
    UI[web UI<br/>ES modules] -->|HTTP + WebSocket| SRV[server<br/>FastAPI routes, sessions, jobs]
    CLI[cli] --> PIPE
    SRV --> PIPE[pipeline<br/>Engine, VideoRenderer, LiveSession]
    PIPE --> PROC[processors<br/>swapper, masks, enhancers, safety]
    PIPE --> FACE[face<br/>detector, recognizer, tracking]
    PIPE --> MEDIA[media<br/>FFmpeg pipes, image I/O]
    PROC --> MOD[models<br/>registry, store, SessionPool]
    FACE --> MOD
```

Dependencies point downward only. `models` knows nothing about faces, `face` and `processors` know nothing about HTTP, and the server holds no processing logic of its own.

## Engine

`pipeline.Engine` owns one `SessionPool` (an ONNX Runtime session per model and device, created lazily) and the components built on top of it. Two entry points matter:

- `swap_frame(frame, identity, settings, faces=None)` is the pure per-frame operation. It does no safety check and adds no watermark, so callers decide.
- `swap_image(...)` runs the content check, then `swap_frame` under the engine lock, then adds the watermark.
- `swap_mapped(frame, {index: identity}, settings)` does the same with a different identity per face.

`Engine.detect(frame, threshold, size)` keeps one SCRFD instance per input size; 640 is the default, larger sizes find small faces at a higher cost.

`Engine.lock` serialises whole-frame work coming from the photo and video jobs. Live mode does not take it: it runs on its own pinned thread, and ORT sessions are safe to call concurrently.

Restoration models redraw the whole 512 px crop, so their output is blended through the same face-parsing mask as the swap.

## Swap internals

1. Align the face to the InSwapper template at `128 × boost` px (affine estimated from 5 landmarks, LMEDS).
2. Submit mask building (box mask ∩ BiSeNet regions ∩ optional XSeg) to a worker. Both models have their own ORT session and CUDA stream.
3. Pixel boost: reshape the crop `(128, f, 128, f, 3) → (f², 128, 128, 3)`, swap each tile with the identity latent (`ArcFace embedding · emap`, normalised), then re-interleave.
4. LAB mean/std transfer inside the mask, then inverse-warp and alpha-blend only the face's bounding region.

## Video renderer

```
decode thread ──Queue(16)──► GPU thread ──Queue(16)──► encode thread
 ffmpeg → rawvideo            detect · track · swap      rawvideo → ffmpeg (+ original audio)
```

- Decoding and encoding are separate FFmpeg processes connected by pipes, so there is no intermediate file and no re-compression.
- Encoders are probed once with a two-frame test encode. `auto` prefers NVENC, then AMF, QSV and VideoToolbox, and finally libx264.
- A `FaceTracker` assigns track IDs and runs One Euro filters on landmarks and boxes, using frame timestamps.
- Safety checks run every ~2 s of video. Cancelling stops the GPU loop, drains the queues and finalises a valid partial file.
- If the primary operation fails, an encoder error raised while closing never hides the original exception.

## Live

`/api/live` reader task → `latest` slot (overwritten) → worker task → pinned executor thread → reply.

The client keeps one frame in flight. The server only ever processes the newest frame it has received, so latency is bounded by one processing pass.

`LiveSession` is shared by the browser route and `faceswap live`:

- Detection runs at 320 px; a webcam face is large enough and this halves the detector cost.
- The face parser mask is recomputed every third frame (`ReusedParser`). Between refreshes the face barely moves inside the aligned crop, the mean mask difference stays under 1%, and it saves about 18 ms per frame. A new person or changed mask settings force a refresh.
- When the detector misses a face for up to 0.3 s (motion blur, a hand passing by), the last tracked face is reused instead of letting the original face flash through.
- Quality is capped at 256 px and restoration is off; both cost more per frame than the camera interval.

`faceswap live` reads the camera on its own thread that keeps only the newest frame, for the same reason the server drops stale frames. Its output can go to a virtual camera through `pyvirtualcam`; that frame is never mirrored, since call apps mirror the self view themselves.

## Server

| route | purpose |
|---|---|
| `GET /api/status` | device, models, session snapshot (also sets the session cookie) |
| `POST /api/sources`, `DELETE /api/sources[/id]` | source face photos and the averaged identity |
| `POST /api/photo`, `/api/photo/detect` | target photo and face detection |
| `POST /api/video`, `GET /api/video/frame`, `POST /api/video/reference` | target video, frame scrubbing, person picking |
| `POST /api/jobs/{photo,video,models}` | background jobs; poll `GET /api/jobs/{id}` |
| `GET /api/jobs/{id}/preview`, `POST /api/jobs/{id}/cancel` | render preview and cancellation |
| `WS /api/live` | webcam frames |

Sessions are in memory, keyed by an `httponly`, `SameSite=Strict` cookie, and evicted with their files after 6 h idle; the whole work folder is removed when the server stops. `/files/...` only serves files that belong to the requesting session, and the last photo and video result are kept in the session so a page reload shows them again. Errors are `{"error": "<code>"}`. The UI maps codes to messages in `web/js/i18n.js`.

At startup the required models are loaded on a background thread, so the first request does not pay for session creation and CUDA initialisation. GPU jobs are started under a lock that also checks whether another one is running, so two requests cannot start two jobs. Uploads are capped by `max_upload_mb`, and images over 100 megapixels are rejected from their header before decoding. Responses carry a content security policy that only allows the app's own scripts.

## Models

`models.registry` pins each file's URL and the upstream CRC32. `ModelStore.ensure()` downloads to `.part`, resumes with HTTP Range, retries with exponential backoff, verifies the checksum and then renames the file atomically. Verified files are recorded in `.verified.json` by size and mtime, so startup doesn't re-hash about 1 GB of weights.

## Frontend

There is no build step. `web/js/store.js` is a small observable store. Components (`components/*.js`) build their DOM once and patch it on state changes. Each one re-renders only when a derived key changes, so sliders and video players are never rebuilt while you use them. All visual values come from the tokens in `web/css/tokens.css`.
