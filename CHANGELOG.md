# Changelog

## Unreleased

### Added
- `faceswap live`: the webcam swap in a local window, with `--virtual-cam` to use the result as a camera in call and streaming apps (`virtualcam` extra). Takes a video file in place of the camera.
- Recording (MP4 or WebM) and PNG snapshots of the live output in the web app.
- 256 px swap resolution in live mode.

### Changed
- Live mode recomputes the face mask every third frame: about 18 ms less per frame, 19 fps instead of 13 at 720p on an RTX 5060 Laptop GPU.
- Live mode keeps swapping for up to 0.3 s when the detector misses the face, instead of showing the original face for a frame.

### Fixed
- A malformed value for a setting that live mode overrides could fail the request.

## 0.3.0

### Added
- Different identities on different faces: `Engine.swap_mapped`, `faceswap swap --map 0=a.jpg --map 1=b.jpg`.
- Option to keep the target's mouth for better lip sync (`--keep-mouth`, toggle in the mask panel).
- Configurable detector size for small faces in group photos (`--det-size`, detection panel).
- Rendering a video segment from any start time (`--start`, start and length sliders in the UI).
- CLI: `--faces`, `--reference`, GIF output for videos, `batch --skip-existing`, `models remove`, `models clean`, `config`, `--json` for `models list` and `doctor`, download sizes and ETA on progress bars.
- Model downloads from a mirror (`FACESWAP_MODEL_MIRROR`) and an offline mode (`FACESWAP_OFFLINE`).
- Web UI: quality presets, clipboard paste, zoom and pan in the photo viewer, keyboard shortcuts, start/length for videos, encoder shown after a render.
- Content security policy on all responses.
- `py.typed`, a guide to the Python API, wheel checks and a release workflow in CI, dependabot.
- End-to-end tests on public-domain portraits, API job tests and JavaScript unit tests.

### Changed
- Restoration models are blended through the face mask, so hair and background next to the face are no longer redrawn.
- Required models are loaded in the background when the server starts.
- Every preset sets the occlusion mask explicitly.
- The Docker image runs as an unprivileged user.

### Fixed
- Videos with odd width or height failed to encode.
- Writing a video into a folder that did not exist failed.
- Images over 100 MP were decoded in full; they are now rejected from the header.
- The upload limit was only applied to videos.
- Two simultaneous requests could start two GPU jobs.
- The server left uploads and results in the temp folder after exit.
- A page reload lost the finished result.
- One oversized image aborted a whole batch.
- Progress was not shown when CLI output was piped.
- Screen readers did not announce job status or progress.

## 0.2.0

### Added
- Installable package (`pyproject.toml`, `src/` layout) with the `faceswap` command and `serve`, `swap`, `batch`, `models`, `doctor` and `benchmark` subcommands.
- Verified model store: pinned upstream checksums, resumable downloads with retry, and a verification ledger.
- Threaded video renderer on FFmpeg pipes, with automatic hardware encoder selection (NVENC/AMF/QSV/VideoToolbox) and audio passthrough.
- One Euro landmark tracking with per-face track IDs, now used for video as well as live.
- Batch folder processing and per-stage benchmarking.
- Configuration through `faceswap.toml` and `FACESWAP_*` environment variables.
- Test suite, ruff, mypy, GitHub Actions CI on Linux and Windows, Dockerfile, pre-commit hooks.

### Changed
- Server split into routes, schemas, sessions and jobs. Uploads are handled off the event loop.
- Idle sessions and their files are evicted after 6 hours.
- The face-parser mask is computed concurrently with the swap, and only its main output is fetched.

### Fixed
- Video decoding with FFmpeg 7 and later (`-vsync` was removed upstream).
- CLI output on Windows consoles that use legacy code pages.
- Setting the Face Swap home folder now moves the models folder with it.
- NaN/Inf from the fp16 swapper can no longer reach the output image.

## 0.1.0

- First version: web UI for photo, video and live swapping on ONNX Runtime.
