from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
import zlib
from collections.abc import Callable, Iterable
from pathlib import Path

from faceswap.core.config import AppConfig
from faceswap.core.errors import ModelError
from faceswap.core.logging import get_logger
from faceswap.models.registry import MODELS, ModelSpec

log = get_logger("models")

ProgressFn = Callable[[float, str], None]
_CHUNK = 1 << 20
_RETRIES = 4


def crc32_of(path: Path) -> str:
    crc = 0
    with open(path, "rb") as fh:
        while chunk := fh.read(1 << 22):
            crc = zlib.crc32(chunk, crc)
    return f"{crc:08x}"


class ModelStore:
    def __init__(self, root: Path, *, mirror: str | None = None, offline: bool = False):
        self.root = Path(root)
        self.mirror = mirror.rstrip("/") if mirror else None
        self.offline = offline
        self._ledger_path = self.root / ".verified.json"
        self._lock = threading.Lock()
        self._download_locks: dict[str, threading.Lock] = {}

    @classmethod
    def from_config(cls, cfg: AppConfig) -> ModelStore:
        return cls(cfg.models_path, mirror=cfg.model_mirror, offline=cfg.offline)

    def path(self, key: str) -> Path:
        return self.root / MODELS[key].filename

    def url(self, key: str) -> str:
        # a mirror is a plain folder of the .onnx files
        spec = MODELS[key]
        return f"{self.mirror}/{spec.filename}" if self.mirror else spec.url

    def is_present(self, key: str) -> bool:
        return self.path(key).is_file()

    def missing(self, keys: Iterable[str]) -> list[str]:
        return [k for k in keys if not self.is_present(k)]

    def remove(self, key: str) -> bool:
        path = self.path(key)
        if not path.is_file():
            return False
        path.unlink()
        with self._lock:
            ledger = self._ledger()
            if ledger.pop(key, None) is not None:
                self._ledger_path.write_text(json.dumps(ledger, indent=1))
        return True

    def clean(self) -> list[Path]:
        """Delete interrupted downloads and derived caches; models are kept."""
        junk = [*self.root.glob("*.part"), *self.root.glob("*.npy")]
        for path in junk:
            path.unlink()
        return junk

    def disk_usage_mb(self) -> int:
        return sum(self.path(k).stat().st_size for k in MODELS if self.is_present(k)) >> 20

    def _ledger(self) -> dict[str, list[float]]:
        try:
            return json.loads(self._ledger_path.read_text())
        except (OSError, ValueError):
            return {}

    def _stamp(self, path: Path) -> list[float]:
        st = path.stat()
        return [st.st_size, st.st_mtime]

    def _mark_verified(self, key: str) -> None:
        with self._lock:
            ledger = self._ledger()
            ledger[key] = self._stamp(self.path(key))
            self.root.mkdir(parents=True, exist_ok=True)
            self._ledger_path.write_text(json.dumps(ledger, indent=1))

    def verify(self, key: str, *, force: bool = False) -> bool:
        path = self.path(key)
        if not path.is_file():
            return False
        if not force and self._ledger().get(key) == self._stamp(path):
            return True
        ok = crc32_of(path) == MODELS[key].crc32
        if ok:
            self._mark_verified(key)
        return ok

    def ensure(self, key: str, progress: ProgressFn | None = None) -> Path:
        path = self.path(key)
        if path.is_file():
            return path
        lock = self._download_locks.setdefault(key, threading.Lock())
        with lock:
            if not path.is_file():
                if self.offline:
                    raise ModelError(f"{path.name} is missing and offline mode is on", code="models_missing")
                self._download(MODELS[key], progress)
        return path

    def ensure_all(self, keys: Iterable[str], progress: ProgressFn | None = None) -> None:
        todo = self.missing(keys)
        for i, key in enumerate(todo):

            def scaled(frac: float, text: str, i: int = i) -> None:
                if progress:
                    progress((i + frac) / len(todo), text)

            self.ensure(key, scaled)

    def _download(self, spec: ModelSpec, progress: ProgressFn | None) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        part = self.root / f"{spec.filename}.part"
        for attempt in range(1, _RETRIES + 1):
            try:
                self._fetch(self.url(spec.key), spec, part, progress)
                break
            except (urllib.error.URLError, OSError, TimeoutError) as exc:
                if attempt == _RETRIES:
                    raise ModelError(f"{spec.filename}: download failed ({exc})") from exc
                wait = 2**attempt
                log.warning("%s: %s, retrying in %ss (%d/%d)", spec.filename, exc, wait, attempt, _RETRIES)
                time.sleep(wait)

        actual = crc32_of(part)
        if actual != spec.crc32:
            part.unlink(missing_ok=True)
            raise ModelError(f"{spec.filename}: checksum mismatch (got {actual}, expected {spec.crc32})")
        part.replace(self.path(spec.key))
        self._mark_verified(spec.key)
        log.info("%s downloaded and verified", spec.filename)

    @staticmethod
    def _fetch(url: str, spec: ModelSpec, part: Path, progress: ProgressFn | None) -> None:
        offset = part.stat().st_size if part.exists() else 0
        headers = {"User-Agent": "FaceSwap"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:
            if offset and resp.status != 206:  # no Range support, restart
                offset = 0
            total = offset + int(resp.headers.get("Content-Length", 0))
            done = offset
            with open(part, "ab" if offset else "wb") as fh:
                while chunk := resp.read(_CHUNK):
                    fh.write(chunk)
                    done += len(chunk)
                    if progress and total:
                        progress(done / total, f"{spec.filename} {done >> 20}/{total >> 20} MB")
        if total and part.stat().st_size != total:
            raise OSError(f"incomplete ({part.stat().st_size} of {total} bytes)")
