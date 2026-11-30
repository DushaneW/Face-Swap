"""Build the README gallery: comparison grids for photos and side-by-side GIFs for videos.

    python scripts/make_readme_media.py grid -s face.jpg -t a.jpg b.jpg c.jpg -o docs/media/photos.jpg
    python scripts/make_readme_media.py gif  -s face.jpg -t clip.mp4 -o docs/media/clip.gif --seconds 4

Only use media you have the rights to and of people who agreed to be shown.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

from faceswap.media import read_image, write_image
from faceswap.media.ffmpeg import ffmpeg_path, probe
from faceswap.pipeline import Engine, VideoRenderer, preset

BG = (18, 14, 11)  # #0B0E12 in BGR
FG = (245, 241, 237)
MUTED = (172, 158, 146)


def fit(img: np.ndarray, h: int) -> np.ndarray:
    return cv2.resize(img, (round(img.shape[1] * h / img.shape[0]), h), interpolation=cv2.INTER_AREA)


def label(img: np.ndarray, text: str) -> np.ndarray:
    bar = np.full((34, img.shape[1], 3), BG, np.uint8)
    cv2.putText(bar, text, (10, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.55, MUTED, 1, cv2.LINE_AA)
    return np.vstack([bar, img])


def pad_to(img: np.ndarray, w: int) -> np.ndarray:
    if img.shape[1] >= w:
        return img
    pad = np.full((img.shape[0], w - img.shape[1], 3), BG, np.uint8)
    return np.hstack([img, pad])


def face_window(engine: Engine, img: np.ndarray, zoom: float) -> tuple[int, int, int, int]:
    """4:5 window around the largest face, `zoom` face-widths wide."""
    faces = engine.detect(img)
    if not faces:
        return 0, 0, img.shape[1], img.shape[0]
    face = max(faces, key=lambda f: f.area)
    cx, cy = face.center
    w = min(img.shape[1], int(face.width * zoom))
    h = min(img.shape[0], int(w * 1.25))
    x = int(np.clip(cx - w / 2, 0, img.shape[1] - w))
    y = int(np.clip(cy - h * 0.45, 0, img.shape[0] - h))
    return x, y, w, h


def crop(img: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
    x, y, w, h = box
    return img[y : y + h, x : x + w]


def cmd_grid(args: argparse.Namespace) -> None:
    engine = Engine()
    pairs = args.pair or [(s, t) for s in args.source[:1] for t in args.target]
    gap = np.full((args.height, 8, 3), BG, np.uint8)
    rows = []
    for src_path, dst_path in pairs:
        src, dst = read_image(src_path), read_image(dst_path)
        identity = engine.build_identity([src])
        result, _ = engine.swap_image(dst, identity, preset(args.quality))
        box = face_window(engine, dst, args.zoom)
        cells = [
            label(fit(crop(src, face_window(engine, src, args.zoom)), args.height), "source"),
            label(gap, ""),
            label(fit(crop(dst, box), args.height), "target"),
            label(gap, ""),
            label(fit(crop(result, box), args.height), "result (AI)"),
        ]
        rows.append(np.hstack(cells))
    width = max(r.shape[1] for r in rows)
    spacer = np.full((10, width, 3), BG, np.uint8)
    grid = np.vstack([x for r in rows for x in (pad_to(r, width), spacer)][:-1])
    write_image(grid, args.output)
    print(f"wrote {args.output} ({grid.shape[1]}x{grid.shape[0]})")


def cmd_motion(args: argparse.Namespace) -> None:
    """Turn a still portrait into a short clip with a moving, rotating camera (tracking demo)."""
    engine = Engine()
    img = read_image(args.image)
    face = max(engine.detect(img), key=lambda f: f.area)
    cx, cy = face.center
    w, h = args.size
    n = int(args.seconds * args.fps)
    out = cv2.VideoWriter(str(args.output), cv2.VideoWriter.fourcc(*"mp4v"), args.fps, (w, h))
    for i in range(n):
        t = i / n * 2 * np.pi
        zoom = (w / (face.width * 2.4)) * (1 + 0.18 * np.sin(t))
        angle = 9 * np.sin(2 * t)
        dx, dy = 0.22 * face.width * np.sin(t + 0.6), 0.12 * face.width * np.cos(1.5 * t)
        m = cv2.getRotationMatrix2D((float(cx + dx), float(cy + dy)), angle, zoom)
        m[:, 2] += (w / 2 - (cx + dx), h * 0.45 - (cy + dy))
        out.write(cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT))
    out.release()
    print(f"wrote {args.output} ({n} frames)")


def cmd_gif(args: argparse.Namespace) -> None:
    ff = ffmpeg_path()
    if not ff:
        sys.exit("ffmpeg is required for GIFs")
    engine = Engine()
    identity = engine.build_identity([read_image(p) for p in args.source])
    with tempfile.TemporaryDirectory() as tmp:
        swapped = Path(tmp) / "swapped.mp4"
        VideoRenderer(engine).render(args.target, swapped, identity, preset(args.quality), max_seconds=args.seconds)
        info = probe(args.target)
        w = args.width // 2 if args.side_by_side else args.width
        h = round(info.height * w / info.width) // 2 * 2
        if args.side_by_side:
            graph = (
                f"[0:v]trim=0:{args.seconds},setpts=PTS-STARTPTS,scale={w}:{h}[a];"
                f"[1:v]scale={w}:{h}[b];[a][b]hstack,fps={args.fps},split[x][y];"
                "[x]palettegen=max_colors=128:stats_mode=diff[p];[y][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
            )
            cmd = [ff, "-v", "error", "-y", "-i", str(args.target), "-i", str(swapped), "-filter_complex", graph]
        else:
            graph = (
                f"fps={args.fps},scale={w}:{h}:flags=lanczos,split[x][y];"
                "[x]palettegen=max_colors=128:stats_mode=diff[p];[y][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
            )
            cmd = [ff, "-v", "error", "-y", "-i", str(swapped), "-filter_complex", graph]
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([*cmd, "-loop", "0", str(args.output)], check=True)
    size = Path(args.output).stat().st_size >> 10
    print(f"wrote {args.output} ({size} KB)")
    if size > 10_000:
        print("warning: GIFs over ~10 MB load slowly on GitHub, try fewer --seconds or a smaller --width")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("grid")
    g.add_argument("-s", "--source", nargs="+", default=[])
    g.add_argument("-t", "--target", nargs="+", default=[])
    g.add_argument("-p", "--pair", nargs=2, action="append", metavar=("SOURCE", "TARGET"), help="one row per pair")
    g.add_argument("-o", "--output", required=True)
    g.add_argument("--height", type=int, default=300)
    g.add_argument("--zoom", type=float, default=2.6, help="crop width in face widths")
    g.add_argument("--quality", default="best", choices=["fast", "balanced", "best"])
    g.set_defaults(func=cmd_grid)
    m = sub.add_parser("motion")
    m.add_argument("image")
    m.add_argument("-o", "--output", required=True)
    m.add_argument("--seconds", type=float, default=5)
    m.add_argument("--fps", type=int, default=25)
    m.add_argument("--size", type=int, nargs=2, default=(480, 600), metavar=("W", "H"))
    m.set_defaults(func=cmd_motion)
    v = sub.add_parser("gif")
    v.add_argument("-s", "--source", nargs="+", required=True)
    v.add_argument("-t", "--target", required=True)
    v.add_argument("-o", "--output", required=True)
    v.add_argument("--seconds", type=float, default=4)
    v.add_argument("--fps", type=int, default=12)
    v.add_argument("--width", type=int, default=720)
    v.add_argument("--quality", default="balanced", choices=["fast", "balanced", "best"])
    v.add_argument("--no-side-by-side", dest="side_by_side", action="store_false")
    v.set_defaults(func=cmd_gif)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
