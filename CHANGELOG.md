# Changelog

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
