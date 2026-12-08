from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import tempfile
import time
from pathlib import Path

from faceswap import __version__
from faceswap.cli.output import Bar, error, ok, table, warn
from faceswap.core.config import AppConfig, load_config
from faceswap.core.errors import FaceSwapError
from faceswap.core.logging import setup_logging


def _engine(cfg: AppConfig):
    from faceswap.pipeline import Engine

    return Engine(cfg)


def _read(path: str):
    from faceswap.media import read_image

    img = read_image(path)
    if img is None:
        raise SystemExit(error(f"cannot read image: {path}"))
    return img


def _settings(args: argparse.Namespace):
    from faceswap.pipeline import preset

    override = {"target_mode": getattr(args, "mode", "all"), "watermark": not args.no_watermark}
    if getattr(args, "reference", None):
        override["target_mode"] = "reference"
    if getattr(args, "faces", None):
        override.update(target_mode="selected", selected=args.faces)
    if args.enhancer:
        override["enhancer"] = None if args.enhancer == "none" else args.enhancer
    if args.occlusion:
        override["occlusion"] = True
    if args.keep_mouth:
        override["keep_mouth"] = True
    if args.det_size:
        override["det_size"] = args.det_size
    return preset(args.quality, **override)


def _ensure_models(engine, keys: list[str]) -> None:
    missing = engine.store.missing(keys)
    for key in missing:
        bar = Bar(f"download {key}")
        engine.store.ensure(key, bar.progress)
        bar.done()


def _identity(engine, sources: list[str]):
    identity = engine.build_identity([_read(p) for p in sources])
    ok(f"identity from {identity.count} of {len(sources)} photo(s)")
    return identity


def cmd_serve(args: argparse.Namespace, cfg: AppConfig) -> int:
    import threading
    import webbrowser

    import uvicorn

    from faceswap.server import create_app

    engine = _engine(cfg)
    app = create_app(engine, cfg)
    url = f"http://{'127.0.0.1' if cfg.host in ('0.0.0.0', '::') else cfg.host}:{cfg.port}"
    ok(f"Face Swap {__version__} on {engine.pool.device.upper()}  ->  {url}")
    if cfg.host not in ("127.0.0.1", "localhost", "::1"):
        warn("listening on a non-local interface: anyone on your network can use this instance")
    if cfg.open_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=cfg.host, port=cfg.port, log_level="warning")
    return 0


def cmd_swap(args: argparse.Namespace, cfg: AppConfig) -> int:
    from faceswap.media import VIDEO_EXTENSIONS, write_image
    from faceswap.media.ffmpeg import to_gif
    from faceswap.pipeline import VideoRenderer

    if not args.source and not args.map:
        raise SystemExit(error("give the face to put in with -s PHOTO (or --map INDEX=PHOTO)"))
    engine = _engine(cfg)
    settings = _settings(args)
    _ensure_models(engine, settings.required_models())
    if args.map:
        return _swap_mapped(engine, args, settings)
    identity = _identity(engine, args.source)
    reference = engine.build_identity([_read(args.reference)]).embedding if args.reference else None
    target, output = Path(args.target), Path(args.output)

    if target.suffix.lower() in VIDEO_EXTENSIONS:
        if args.faces:
            raise SystemExit(error("--faces only works on images; use --mode largest or --reference for videos"))
        gif = output.suffix.lower() == ".gif"
        with tempfile.TemporaryDirectory() as tmp:
            video_out = Path(tmp) / "render.mp4" if gif else output
            bar = Bar("render")
            result = VideoRenderer(engine).render(
                target,
                video_out,
                identity,
                settings,
                reference=reference,
                start=args.start,
                max_seconds=args.max_seconds,
                on_progress=lambda p: bar.update(p.fraction, f"{p.done}/{p.total}  {p.fps:4.1f} fps"),
            )
            bar.done()
            if gif:
                to_gif(video_out, output)
        ok(f"{result.frames} frames in {result.elapsed:.1f}s with {result.encoder} -> {output}")
    else:
        t = time.perf_counter()
        out, n = engine.swap_image(_read(str(target)), identity, settings, reference)
        write_image(out, output)
        ok(f"swapped {n} face(s) in {(time.perf_counter() - t) * 1000:.0f} ms -> {output}")
    return 0


def _swap_mapped(engine, args: argparse.Namespace, settings) -> int:
    from faceswap.media import VIDEO_EXTENSIONS, write_image

    if Path(args.target).suffix.lower() in VIDEO_EXTENSIONS:
        raise SystemExit(error("--map only works on images"))
    mapping = {index: engine.build_identity([_read(path)]) for index, path in args.map}
    out, n = engine.swap_mapped(_read(args.target), mapping, settings)
    write_image(out, args.output)
    ok(f"swapped {n} face(s) -> {args.output}")
    return 0


def cmd_batch(args: argparse.Namespace, cfg: AppConfig) -> int:
    from faceswap.pipeline.batch import find_images, run_batch

    if not args.source:
        raise SystemExit(error("give the face to put in with -s PHOTO"))
    engine = _engine(cfg)
    settings = _settings(args)
    _ensure_models(engine, settings.required_models())
    identity = _identity(engine, args.source)
    inputs = find_images(Path(args.input), args.recursive)
    if not inputs:
        raise SystemExit(error(f"no images in {args.input}"))
    bar = Bar("batch")
    failed = existing = 0
    for i, item in enumerate(
        run_batch(
            engine,
            identity,
            inputs,
            Path(args.output),
            settings,
            fmt=f".{args.format}",
            root=Path(args.input),
            skip_existing=args.skip_existing,
        ),
        1,
    ):
        failed += bool(item.error)
        existing += item.skipped
        bar.update(i / len(inputs), f"{i}/{len(inputs)}  {item.source.name}")
    bar.done()
    done = len(inputs) - failed - existing
    (warn if failed else ok)(f"{done} done, {existing} already there, {failed} failed -> {args.output}")
    return 0


def cmd_live(args: argparse.Namespace, cfg: AppConfig) -> int:
    from faceswap.cli.live import KEYS, LiveLoop, open_virtual_camera
    from faceswap.media.camera import open_source

    engine = _engine(cfg)
    _ensure_models(engine, ["scrfd_2.5g", "arcface_w600k_r50", "inswapper_128_fp16", "bisenet_resnet_34", "open_nsfw"])
    identity = _identity(engine, args.source)
    if engine.pool.device == "cpu":
        warn("running on CPU: expect a few frames per second at best")
    source = open_source(args.input, args.width, args.height, loop=args.loop)
    ok(f"{args.input}: {source.width}x{source.height} at {source.fps:.0f} fps")
    virtual = open_virtual_camera(source.width, source.height, source.fps) if args.virtual_cam else None
    if virtual is not None:
        ok(f"virtual camera: {virtual.device}")
    if not args.no_window:
        print(f"  {KEYS}")
    loop = LiveLoop(
        engine,
        identity,
        source,
        boost=args.size // 128,
        mirror=not args.no_mirror,
        window=not args.no_window,
        virtual=virtual,
        log=ok,
    )
    try:
        stats = loop.run(args.max_frames)
    finally:
        source.close()
        if virtual is not None:
            virtual.close()
    ok(f"{stats.frames} frames, face swapped in {stats.swapped}, {stats.mean_ms:.1f} ms per frame on average")
    return 0


def cmd_models(args: argparse.Namespace, cfg: AppConfig) -> int:
    from faceswap.models import MODELS, REQUIRED, ModelStore

    store = ModelStore.from_config(cfg)
    if args.action == "list" and args.json:
        items = [
            {
                "key": k,
                "file": m.filename,
                "role": m.role.value,
                "size_mb": m.size_mb,
                "required": m.required,
                "license": m.license,
                "present": store.is_present(k),
                "path": str(store.path(k)),
            }
            for k, m in MODELS.items()
        ]
        print(json.dumps(items, indent=2))
        return 0
    if args.action == "list":
        rows = [
            [
                k,
                m.role.value,
                f"{m.size_mb} MB",
                "required" if m.required else "optional",
                "ready" if store.is_present(k) else "-",
                m.license,
            ]
            for k, m in MODELS.items()
        ]
        table(["model", "role", "size", "", "status", "license"], rows)
        print(f"\n{store.root}  ({store.disk_usage_mb()} MB on disk)")
        return 0
    if args.action == "clean":
        ok(f"removed {len(store.clean())} leftover file(s) from {store.root}")
        return 0
    keys = list(REQUIRED) if args.which == "required" else list(MODELS) if args.which == "all" else [args.which]
    if args.which not in ("required", "all") and args.which not in MODELS:
        raise SystemExit(error(f"unknown model '{args.which}', expected one of: {', '.join(MODELS)}"))
    if args.action == "remove":
        if args.which in ("required", "all"):
            raise SystemExit(error("name the model to remove, e.g. faceswap models remove codeformer"))
        if MODELS[args.which].required:
            warn(f"{args.which} is required and will be downloaded again on next use")
        removed = store.remove(args.which)
        (ok if removed else warn)(f"{args.which}: {'removed' if removed else 'not downloaded'}")
        return 0
    if args.action == "download":
        for key in store.missing(keys):
            bar = Bar(key)
            store.ensure(key, bar.progress)
            bar.done()
        ok("all requested models present")
        return 0
    bad = 0
    for key in keys:
        if not store.is_present(key):
            warn(f"{key}: not downloaded")
        elif store.verify(key, force=True):
            ok(f"{key}: checksum ok")
        else:
            bad += 1
            error(f"{key}: checksum MISMATCH (delete it and download again)")
    return 1 if bad else 0


def cmd_doctor(args: argparse.Namespace, cfg: AppConfig) -> int:
    import platform

    import onnxruntime as ort

    from faceswap.media.ffmpeg import ffmpeg_path, ffprobe_path, pick_encoder, usable_encoders
    from faceswap.models import REQUIRED, ModelStore, available_devices, default_device
    from faceswap.server.context import gpu_name

    checks: list[dict] = []

    def check(name: str, passed: bool, detail: str, *, blocking: bool = False) -> None:
        checks.append({"check": name, "ok": passed, "blocking": blocking and not passed, "detail": detail})

    check("version", True, f"Face Swap {__version__}, Python {platform.python_version()}, {platform.system()}")
    check("runtime", True, f"onnxruntime {ort.__version__}: {', '.join(available_devices())}")
    gpu = gpu_name()
    check("gpu", bool(gpu), gpu or "no NVIDIA GPU detected, DirectML or CPU will be used")
    if default_device() == "cpu":
        check("device", False, "running on CPU: photos work, video is slow, live mode is not usable")
    ff = ffmpeg_path()
    check("ffmpeg", bool(ff), ff or "not found: videos are written without audio", blocking=True)
    if ff:
        check("ffprobe", bool(ffprobe_path()), ffprobe_path() or "missing: rotation metadata is ignored")
        check("encoders", True, f"{', '.join(usable_encoders()) or 'none'}; auto picks {pick_encoder()}")
    store = ModelStore.from_config(cfg)
    missing = store.missing(REQUIRED)
    check(
        "models",
        not missing,
        f"missing {', '.join(missing)} (run: faceswap models download)" if missing else str(store.root),
        blocking=True,
    )
    if args.deep:
        from faceswap.pipeline import Engine

        engine = Engine(cfg)
        for key in [k for k in REQUIRED if store.is_present(k)]:
            check(f"load {key}", True, engine.pool.get(key).get_providers()[0])

    healthy = not any(c["blocking"] for c in checks)
    if args.json:
        print(json.dumps({"ok": healthy, "checks": checks}, indent=2))
    else:
        for c in checks:
            (ok if c["ok"] else warn)(f"{c['check']}: {c['detail']}")
    return 0 if healthy else 1


def cmd_config(args: argparse.Namespace, cfg: AppConfig) -> int:
    values = {f.name: getattr(cfg, f.name) for f in dataclasses.fields(cfg)}
    values["models_dir"] = cfg.models_path
    if args.json:
        print(json.dumps({k: str(v) if isinstance(v, Path) else v for k, v in values.items()}, indent=2))
    else:
        table(["setting", "value"], [[k, str(v)] for k, v in values.items()])
        print(f"\nfile: {cfg.home / 'faceswap.toml'}  env: FACESWAP_<SETTING>")
    return 0


def cmd_benchmark(args: argparse.Namespace, cfg: AppConfig) -> int:
    from faceswap.pipeline.benchmark import run_benchmark

    engine = _engine(cfg)
    _ensure_models(
        engine,
        engine.store.missing(
            ["scrfd_2.5g", "arcface_w600k_r50", "inswapper_128_fp16", "bisenet_resnet_34", "open_nsfw"]
        ),
    )
    identity = engine.build_identity([_read(args.source)])
    frame = _read(args.target or args.source)
    timings = run_benchmark(engine, frame, identity, runs=args.runs)
    print(f"\n{engine.pool.device.upper()}, {frame.shape[1]}x{frame.shape[0]}, {args.runs} runs\n")
    table(
        ["stage", "median", "p95", "fps"],
        [[t.stage, f"{t.median_ms:.1f} ms", f"{t.p95_ms:.1f} ms", f"{t.fps:.1f}"] for t in timings],
    )
    return 0


def _indices(text: str) -> tuple[int, ...]:
    try:
        return tuple(int(x) for x in text.split(",") if x.strip())
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected numbers like 0,2 but got '{text}'") from None


def _mapping(text: str) -> tuple[int, str]:
    index, sep, path = text.partition("=")
    if not sep or not index.strip().isdigit() or not path:
        raise argparse.ArgumentTypeError(f"expected INDEX=PHOTO, e.g. 0=me.jpg, but got '{text}'")
    return int(index), path


def _add_quality_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("-s", "--source", nargs="+", default=[], help="photo(s) of the face to put in")
    p.add_argument(
        "--quality",
        default="balanced",
        choices=["fast", "balanced", "best"],
        help="preset: fast=128px, balanced=256px+GFPGAN, best=512px+CodeFormer+occlusion",
    )
    p.add_argument("--enhancer", choices=["none", "gfpgan", "codeformer", "gpen"], help="override the preset")
    p.add_argument("--occlusion", action="store_true", help="keep hands/objects in front of the face")
    p.add_argument("--keep-mouth", action="store_true", help="keep the target's lips (better lip sync)")
    p.add_argument("--det-size", type=int, metavar="PX", help="detector input size, 1024+ finds small faces")
    p.add_argument("--no-watermark", action="store_true", help="omit the AI badge (metadata is still written)")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="faceswap", description="Local face swap for photos, video and webcam.")
    p.add_argument("--version", action="version", version=f"faceswap {__version__}")
    p.add_argument("--config", help="path to faceswap.toml")
    p.add_argument("--device", help="cuda | tensorrt | directml | coreml | rocm | cpu")
    p.add_argument("--models-dir", help="where models are stored")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="command", metavar="command")

    s = sub.add_parser("serve", help="start the web app (default)")
    s.add_argument("--host")
    s.add_argument("--port", type=int)
    s.add_argument("--lang", choices=["en", "pl"])
    s.add_argument("--no-browser", action="store_true")
    s.set_defaults(func=cmd_serve)

    sw = sub.add_parser("swap", help="swap faces in one image or video")
    _add_quality_args(sw)
    sw.add_argument("-t", "--target", required=True)
    sw.add_argument("-o", "--output", required=True)
    sw.add_argument("--mode", default="all", choices=["all", "largest"])
    sw.add_argument(
        "--map", type=_mapping, action="append", metavar="INDEX=PHOTO", help="image: a different person per face"
    )
    sw.add_argument("--reference", metavar="PHOTO", help="only replace the person shown in this photo")
    sw.add_argument("--faces", type=_indices, metavar="0,2", help="image: only these faces, numbered left to right")
    sw.add_argument("--start", type=float, default=0.0, metavar="SECONDS", help="video: start rendering here")
    sw.add_argument("--max-seconds", type=float, metavar="SECONDS", help="video: render at most this much")
    sw.set_defaults(func=cmd_swap)

    b = sub.add_parser("batch", help="swap faces in every image of a folder")
    _add_quality_args(b)
    b.add_argument("-i", "--input", required=True, help="input folder")
    b.add_argument("-o", "--output", required=True, help="output folder")
    b.add_argument("-r", "--recursive", action="store_true")
    b.add_argument("--format", default="png", choices=["png", "jpg", "webp"])
    b.add_argument("--mode", default="all", choices=["all", "largest"])
    b.add_argument("--skip-existing", action="store_true", help="leave images that already have an output alone")
    b.set_defaults(func=cmd_batch)

    lv = sub.add_parser("live", help="swap your webcam in a local window, optionally into a virtual camera")
    lv.add_argument("-s", "--source", nargs="+", required=True, help="photo(s) of the face to put in")
    lv.add_argument("-i", "--input", default="0", help="camera index or a video file to use instead (default 0)")
    lv.add_argument("--size", type=int, default=128, choices=[128, 256], help="swap resolution, 256 is sharper")
    lv.add_argument("--width", type=int, default=1280, help="requested camera width")
    lv.add_argument("--height", type=int, default=720, help="requested camera height")
    lv.add_argument("--virtual-cam", action="store_true", help="also send the result to a virtual camera")
    lv.add_argument("--no-window", action="store_true", help="no preview window (with --virtual-cam)")
    lv.add_argument("--no-mirror", action="store_true", help="show the preview unmirrored")
    lv.add_argument("--loop", action="store_true", help="video input: start over at the end")
    lv.add_argument("--max-frames", type=int, metavar="N", help="stop after N frames")
    lv.set_defaults(func=cmd_live)

    m = sub.add_parser("models", help="list, download or verify models")
    m.add_argument("action", choices=["list", "download", "verify", "remove", "clean"])
    m.add_argument("which", nargs="?", default="required", help="required | all | <model key>")
    m.add_argument("--json", action="store_true", help="list: machine-readable output")
    m.set_defaults(func=cmd_models)

    d = sub.add_parser("doctor", help="diagnose GPU, ffmpeg and model setup")
    d.add_argument("--deep", action="store_true", help="also load every required model")
    d.add_argument("--json", action="store_true")
    d.set_defaults(func=cmd_doctor)

    cf = sub.add_parser("config", help="show the effective configuration")
    cf.add_argument("--json", action="store_true")
    cf.set_defaults(func=cmd_config)

    bm = sub.add_parser("benchmark", help="time each pipeline stage on this machine")
    bm.add_argument("-s", "--source", required=True, help="photo with a face (also the target by default)")
    bm.add_argument("-t", "--target")
    bm.add_argument("--runs", type=int, default=20)
    bm.set_defaults(func=cmd_benchmark)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    cfg = load_config(
        args.config,
        device=args.device,
        models_dir=args.models_dir,
        host=getattr(args, "host", None),
        port=getattr(args, "port", None),
        lang=getattr(args, "lang", None),
    )
    if getattr(args, "no_browser", False):
        cfg.open_browser = False
    setup_logging("DEBUG" if args.verbose else cfg.log_level)
    func = getattr(args, "func", cmd_serve)
    try:
        return func(args, cfg)
    except FaceSwapError as exc:
        error(f"{exc.code}: {exc}")
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
