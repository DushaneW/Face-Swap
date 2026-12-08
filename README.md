# Face Swap

[![CI](https://github.com/DushaneW/Face-Swap/actions/workflows/ci.yml/badge.svg)](https://github.com/DushaneW/Face-Swap/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10--3.12-3776AB)
![License](https://img.shields.io/badge/code-MIT-informational)
![Runtime](https://img.shields.io/badge/ONNX%20Runtime-CUDA%20%7C%20TensorRT%20%7C%20DirectML%20%7C%20CPU-555)

Face swapping for photos, video and webcam that runs on your own machine. Built on InSwapper and ONNX Runtime, with a web UI and a CLI. Inspired by [SimSwap](https://github.com/neuralchen/SimSwap).

<p align="center">
  <img src="docs/media/hero.gif" width="600" alt="Mona Lisa with the face from Girl with a Pearl Earring, original on the left, swapped on the right">
</p>

## News

- **2026-12-02** v0.3.0: a different person per face, keep-original-mouth for lip sync, small-face detection, video segments and GIF output, presets, zoom and clipboard paste in the UI, model mirror and offline mode, and fixes for odd-sized videos, huge images and concurrent jobs.
- **2026-11-30** v0.2.0: installable package and CLI, threaded FFmpeg video pipeline with NVENC, One Euro tracking for video, verified model downloads, test suite and CI. See the [changelog](CHANGELOG.md).
- **2026-11-30** v0.1.0: first release with photo, video and live modes.

## Results

### Photos

<p align="center"><img src="docs/media/photos.jpg" width="640" alt="Source, target and result for four public-domain portraits"></p>

Only the identity changes. Expression, head pose, lighting, hair and background stay from the target. Rows: Vermeer onto Mona Lisa, Van Gogh onto Gilbert Stuart's Washington, Mona Lisa onto Lady with an Ermine, Rembrandt onto David's Napoleon. All with the `best` preset.

### Video

<p align="center">
  <img src="docs/media/video_2.gif" width="440" alt="Van Gogh's face on Washington's portrait during camera motion">
  <img src="docs/media/video_3.gif" width="440" alt="Lady with an Ermine's face on Ginevra de' Benci during camera motion">
</p>

Left: original, right: Face Swap, `balanced` preset. The clips are synthetic zoom, pan and rotation moves over the paintings, made with `scripts/make_readme_media.py motion`. The face stays locked through the motion thanks to per-face One Euro landmark filtering.

Live mode runs the same pipeline on a webcam at about 19 fps (53 ms per 720p frame) on an RTX 5060 Laptop GPU, in the browser or in a local window that can feed a virtual camera.

All source images are public-domain paintings; see [credits](docs/media/CREDITS.md).

## Installation

Requirements: Python 3.10–3.12, an NVIDIA GPU (CUDA) or any DirectX 12 GPU on Windows (DirectML). FFmpeg is needed to keep audio in videos. It runs on CPU too, but slowly.

```bat
:: Windows
git clone https://github.com/DushaneW/Face-Swap.git
cd Face-Swap
install.bat
start.bat
```

```bash
# Linux / macOS
git clone https://github.com/DushaneW/Face-Swap.git && cd Face-Swap
./install.sh
source .venv/bin/activate && faceswap serve
```

The installer picks the right ONNX Runtime build, downloads the required models (about 550 MB, checksum-verified) and runs `faceswap doctor`. Then open http://127.0.0.1:7860.

Manual install: `pip install -e ".[cuda]"`, or `".[directml]"` or `".[cpu]"`. Install only one of them: they all provide the same `onnxruntime` module and overwrite each other.

Docker (NVIDIA): `docker build -t faceswap . && docker run --gpus all -p 7860:7860 -v faceswap-data:/data faceswap`

## Usage

### Web app

`faceswap serve` (or `start.bat`) opens the app with three modes:

- **Photo**: add one or more photos of your face and a target photo (drop, browse or paste with Ctrl+V). Click the detected faces to pick which ones to replace. Compare before/after with the slider, zoom in with the mouse wheel and download the PNG.
- **Video**: replace everyone, the largest face, or one person you pick from any frame. Choose where to start and how long to render, watch a live preview and cancel at any time.
- **Live**: webcam in, swapped stream out. 128 px is the smoothest; 256 px is sharper at about a third of the frame rate. Save a snapshot or record the output to MP4 (WebM in browsers without MP4 recording).

The right-hand panel has quality presets, the restoration model, masks (including keeping the original mouth for lip sync) and the detector settings; a larger detector finds small faces in group photos. Press `?` for keyboard shortcuts.

### Command line

```bash
faceswap swap -s me.jpg -t photo.jpg -o out.png
faceswap swap -s me1.jpg me2.jpg -t clip.mp4 -o out.mp4 --quality best
faceswap swap -s me.jpg -t clip.mp4 -o scene.gif --start 42 --max-seconds 4    # GIF of one scene
faceswap swap -s me.jpg -t talk.mp4 -o out.mp4 --keep-mouth                      # original lips, better lip sync
faceswap swap -s me.jpg -t group.jpg -o out.png --faces 0,2                      # faces numbered left to right
faceswap swap -s me.jpg -t party.mp4 -o out.mp4 --reference them.jpg             # only that person
faceswap swap -t group.jpg -o out.png --map 0=me.jpg --map 1=friend.jpg          # a different person per face
faceswap swap -s me.jpg -t crowd.jpg -o out.png --det-size 1024                  # find small faces
faceswap batch -s me.jpg -i ./photos -o ./out -r --format jpg --skip-existing
```

Live without the browser:

```bash
faceswap live -s me.jpg                         # preview window, camera 0
faceswap live -s me.jpg --virtual-cam           # also a webcam for Zoom, Meet, Teams, Discord or OBS
faceswap live -s me.jpg -i 1 --size 256         # second camera, sharper swap
faceswap live -s me.jpg -i clip.mp4 --no-window # a video file in place of the camera
```

In the window, space pauses the swap, `m` mirrors the preview, `s` saves a PNG and `q` quits. The virtual camera needs `pip install -e ".[cuda,virtualcam]"` plus OBS Studio on Windows and macOS (it provides the camera driver) or v4l2loopback on Linux. Pick "OBS Virtual Camera" as the camera in the other app.

Maintenance:

```bash
faceswap doctor [--json]          # GPU runtime, FFmpeg, encoders, models
faceswap models list [--json]
faceswap models download all      # or: required, or one model name
faceswap models verify all        # re-check checksums
faceswap models remove codeformer
faceswap models clean             # interrupted downloads and caches
faceswap config                   # effective settings and where they come from
faceswap benchmark -s me.jpg
```

| preset | swap resolution | restoration | occlusion mask |
|---|---|---|---|
| `fast` | 128 px | none | off |
| `balanced` (default) | 256 px | GFPGAN 1.4 | off |
| `best` | 512 px | CodeFormer | on |

Global options: `--device cuda|tensorrt|directml|coreml|cpu`, `--models-dir DIR`, `--config FILE`, `-v`. Settings can also come from `faceswap.toml` or `FACESWAP_*` environment variables, e.g. `FACESWAP_VIDEO_ENCODER=hevc_nvenc`. `FACESWAP_MODEL_MIRROR` downloads models from your own folder of `.onnx` files instead of GitHub, and `FACESWAP_OFFLINE=1` never downloads.

To use the engine from your own code, see [docs/python-api.md](docs/python-api.md).

## Performance

`faceswap benchmark` on an RTX 5060 Laptop GPU, CUDA, 910×512 frame:

| stage | median |
|---|---|
| detection (SCRFD 640) | 13.6 ms |
| swap at 128 / 256 / 512 px | 54 / 124 / 444 ms |
| GFPGAN restoration | 95 ms |
| live, 720p, end to end at 128 / 256 px | 53 / 155 ms (19 / 6 fps) |

TensorRT (`--device tensorrt`, needs the TensorRT libraries installed) is the fastest option on NVIDIA cards.

## How it works

```
SCRFD (faces + 5 landmarks) → One Euro tracking → ArcFace identity
→ InSwapper 128 with pixel boost (256/512) → BiSeNet + XSeg masks
→ LAB colour match → GFPGAN / CodeFormer / GPEN → blend back
```

Video is decoded and encoded by FFmpeg on separate threads while the GPU works on the frames in between. The encoder is picked automatically: NVENC, AMF, QuickSync or VideoToolbox when available, otherwise libx264. Details are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Models

| model | used for | size | license |
|---|---|---|---|
| scrfd_2.5g | detection | 3 MB | InsightFace, non-commercial |
| arcface_w600k_r50 | identity | 166 MB | InsightFace, non-commercial |
| inswapper_128_fp16 | swap | 265 MB | InsightFace, non-commercial |
| bisenet_resnet_34 | face mask | 89 MB | MIT |
| open_nsfw | content filter | 23 MB | BSD-2-Clause |
| xseg_1 | occlusion mask | 67 MB | GPL-3.0 |
| gfpgan_1.4 | restoration | 325 MB | Apache-2.0 |
| codeformer | restoration | 360 MB | S-Lab 1.0, non-commercial |
| gpen_bfr_512 | restoration | 271 MB | non-commercial |

Weights are downloaded from the FaceFusion asset mirror and are not covered by this repository's MIT license. Because the InsightFace models are non-commercial only, so is Face Swap with these weights.

## FAQ

**Only `cpu` shows up in `faceswap doctor`.** The CPU build of onnxruntime replaced the GPU one. Run `pip uninstall -y onnxruntime onnxruntime-gpu && pip install -e ".[cuda]"`.

**My video has no sound.** Install FFmpeg (`winget install Gyan.FFmpeg` on Windows) and restart.

**The face looks soft.** Use 256 or 512 px and turn on a restoration model. Several sharp source photos also help.

**A face isn't detected.** Lower the detection threshold in the Detection panel.

## Responsible use

Use Face Swap only with faces of people who agreed to it. Don't use it for intimate images, impersonation, fraud or disinformation; in many countries these are crimes. Face Swap refuses explicit input and marks every output as AI-generated with a small badge and file metadata. Please keep that if you fork it.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security issues: [SECURITY.md](SECURITY.md).


