from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from faceswap.core.errors import FaceSwapError
from faceswap.core.logging import get_logger
from faceswap.media.image import IMAGE_EXTENSIONS, read_image, write_image
from faceswap.pipeline.engine import Engine, SourceIdentity
from faceswap.pipeline.settings import Settings

log = get_logger("batch")


@dataclass
class BatchItem:
    source: Path
    output: Path | None
    faces: int
    error: str | None = None
    skipped: bool = False


def find_images(folder: Path, recursive: bool = False) -> list[Path]:
    pattern = "**/*" if recursive else "*"
    return sorted(p for p in folder.glob(pattern) if p.suffix.lower() in IMAGE_EXTENSIONS and p.is_file())


def run_batch(
    engine: Engine,
    identity: SourceIdentity,
    inputs: list[Path],
    out_dir: Path,
    settings: Settings,
    *,
    suffix: str = "_faceswap",
    fmt: str = ".png",
    root: Path | None = None,
    skip_existing: bool = False,
) -> Iterator[BatchItem]:
    for path in inputs:
        rel = path.relative_to(root).parent if root else Path()
        target = out_dir / rel / f"{path.stem}{suffix}{fmt}"
        item = BatchItem(path, None, 0)
        if skip_existing and target.exists():
            item.output, item.skipped = target, True
            yield item
            continue
        try:
            frame = read_image(path)
            if frame is None:
                item.error = "unreadable"
            else:
                out, n = engine.swap_image(frame, identity, settings)
                item.output, item.faces = write_image(out, target), n
        except FaceSwapError as exc:
            item.error = exc.code
        if item.error:
            log.info("%s: %s", path.name, item.error)
        yield item
