from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import onnxruntime as ort

from faceswap.core.logging import get_logger
from faceswap.models.store import ModelStore, ProgressFn

log = get_logger("runtime")

DEVICES: dict[str, str] = {
    "cuda": "CUDAExecutionProvider",
    "tensorrt": "TensorrtExecutionProvider",
    "directml": "DmlExecutionProvider",
    "coreml": "CoreMLExecutionProvider",
    "rocm": "ROCMExecutionProvider",
    "cpu": "CPUExecutionProvider",
}
_PREFERENCE = ("cuda", "directml", "coreml", "rocm", "cpu")
_dlls_loaded = False


def _preload_cuda() -> None:
    # CUDA/cuDNN from the pip wheels have to be loaded before the first session
    global _dlls_loaded
    if _dlls_loaded:
        return
    _dlls_loaded = True
    if hasattr(ort, "preload_dlls"):
        try:
            ort.preload_dlls()
        except Exception as exc:  # pragma: no cover
            log.debug("preload_dlls failed: %s", exc)


def available_devices() -> list[str]:
    providers = set(ort.get_available_providers())
    return [name for name, provider in DEVICES.items() if provider in providers]


def default_device() -> str:
    devices = available_devices()
    return next((d for d in _PREFERENCE if d in devices), "cpu")


def provider_chain(device: str, cache_dir: Path) -> list[Any]:
    if device in ("cuda", "tensorrt"):
        _preload_cuda()
    # DEFAULT falls back to slow conv kernels on Blackwell, HEURISTIC is 2-3x faster there
    cuda = ("CUDAExecutionProvider", {"cudnn_conv_algo_search": "HEURISTIC"})
    if device == "cuda":
        return [cuda, "CPUExecutionProvider"]
    if device == "tensorrt":
        trt = (
            "TensorrtExecutionProvider",
            {
                "trt_fp16_enable": True,
                "trt_engine_cache_enable": True,
                "trt_engine_cache_path": str(cache_dir / "trt_cache"),
                "trt_timing_cache_enable": True,
            },
        )
        return [trt, cuda, "CPUExecutionProvider"]
    provider = DEVICES.get(device, "CPUExecutionProvider")
    return [provider] if provider == "CPUExecutionProvider" else [provider, "CPUExecutionProvider"]


class SessionPool:
    def __init__(self, store: ModelStore, device: str | None = None):
        self.store = store
        self.device = device or default_device()
        self._sessions: dict[tuple[str, str], ort.InferenceSession] = {}
        self._lock = threading.RLock()

    def set_device(self, device: str) -> None:
        if device not in DEVICES:
            raise ValueError(f"unknown device '{device}'")
        with self._lock:
            if device != self.device:
                log.info("switching device %s -> %s", self.device, device)
                self.device = device
                self._sessions.clear()

    def get(self, key: str, progress: ProgressFn | None = None) -> ort.InferenceSession:
        sk = (key, self.device)
        session = self._sessions.get(sk)
        if session is not None:
            return session
        path = self.store.ensure(key, progress)
        with self._lock:
            if sk not in self._sessions:
                opts = ort.SessionOptions()
                opts.log_severity_level = 3
                opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                session = ort.InferenceSession(
                    str(path), sess_options=opts, providers=provider_chain(self.device, self.store.root)
                )
                active = session.get_providers()[0]
                if active != DEVICES.get(self.device) and self.device != "cpu":
                    log.warning("%s: %s unavailable, running on %s", key, self.device, active)
                self._sessions[sk] = session
            return self._sessions[sk]

    def loaded(self) -> list[str]:
        return [key for key, device in self._sessions if device == self.device]

    def warmup(self, keys: list[str]) -> None:
        for key in keys:
            self.get(key)
