# Contributing

## Setup

```bash
git clone https://github.com/DushaneW/Face-Swap.git && cd Face-Swap
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[cuda,dev]"                          # or ".[cpu,dev]"; never both runtimes
pre-commit install
faceswap models download                               # lets the model tests run locally
```

## Before opening a pull request

```bash
ruff check src tests
ruff format --check src tests
mypy
pytest
```

CI runs the same checks on Linux and Windows with the CPU runtime. Tests that need the ONNX models are marked `models` and skip when the weights are absent, so run them locally whenever you touch `face/`, `processors/` or `pipeline/`.

## README media

The images and GIFs in `docs/media/` are generated with:

```bash
python scripts/make_readme_media.py grid -s face.jpg -t a.jpg b.jpg c.jpg -o docs/media/photos.jpg
python scripts/make_readme_media.py gif  -s face.jpg -t clip.mp4 -o docs/media/video_1.gif --seconds 4
```

Use only media you own and people who agreed to be shown. Keep GIFs under ~8 MB.

## Guidelines

- Keep the dependency direction: `server`/`cli` → `pipeline` → `processors`/`face`/`media` → `models` → `core`.
- Processing code must not import FastAPI, and route handlers must not contain image processing.
- New settings go into `pipeline.Settings` with validation and a test. The UI reads them by name.
- New models go into `models/registry.py` with their upstream checksum and license.
- Don't commit model weights or media of real people. The pre-commit hook rejects files over 2 MB.
- UI strings live in `web/js/i18n.js` in both English and Polish.
- Don't remove or weaken the consent step, the content filter or the output labelling.
