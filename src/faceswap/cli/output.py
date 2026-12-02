from __future__ import annotations

import os
import shutil
import sys
import time

_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
if _COLOR and sys.platform == "win32":
    os.system("")  # enables ANSI colours in the Windows console

for _stream in (sys.stdout, sys.stderr):  # cp1252 consoles
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(errors="replace")


def _can_print(text: str) -> bool:
    try:
        text.encode(sys.stdout.encoding or "ascii")
        return True
    except (UnicodeEncodeError, LookupError):
        return False


_UNICODE = _can_print("✓✗█░")
_OK, _ERR = ("✓", "✗") if _UNICODE else ("+", "x")
_FULL, _EMPTY = ("█", "░") if _UNICODE else ("#", "-")


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _COLOR else text


def ok(msg: str) -> None:
    print(f"{_c('32', _OK)} {msg}")


def warn(msg: str) -> None:
    print(f"{_c('33', '!')} {msg}")


def error(msg: str) -> str:
    print(f"{_c('31', _ERR)} {msg}", file=sys.stderr)
    return msg


def table(headers: list[str], rows: list[list[str]]) -> None:
    widths = [max(len(str(x)) for x in col) for col in zip(headers, *rows, strict=False)]
    line = "  ".join(h.ljust(w) for h, w in zip(headers, widths, strict=False))
    print(_c("1", line))
    for row in rows:
        print("  ".join(str(x).ljust(w) for x, w in zip(row, widths, strict=False)))


class Bar:
    def __init__(self, label: str):
        self.label = label
        self.start = time.perf_counter()
        self._last = 0.0
        self._logged = -1
        self.tty = sys.stdout.isatty()

    def update(self, frac: float, info: str = "") -> None:
        if not self.tty:  # logs and CI: one line per 10%
            step = int(min(max(frac, 0), 1) * 10)
            if step > self._logged:
                self._logged = step
                print(f"{self.label} {step * 10:3d}%  {info}".rstrip(), flush=True)
            return
        now = time.perf_counter()
        if now - self._last < 0.1 and frac < 1:
            return
        self._last = now
        width = max(10, min(40, shutil.get_terminal_size().columns - 60))
        filled = int(width * min(max(frac, 0), 1))
        bar = _FULL * filled + _EMPTY * (width - filled)
        eta = self.eta(frac)
        sys.stdout.write(f"\r{self.label:<18} {bar} {frac * 100:5.1f}%  {info}{f'  ETA {eta}' if eta else ''}\033[K")
        sys.stdout.flush()

    def eta(self, frac: float) -> str:
        elapsed = time.perf_counter() - self.start
        if frac < 0.02 or frac >= 1 or elapsed < 1:
            return ""
        left = int(elapsed * (1 - frac) / frac)
        return f"{left // 60}:{left % 60:02d}"

    def progress(self, frac: float, text: str = "") -> None:
        self.update(frac, text.split(" ", 1)[-1])  # "file.onnx 12/265 MB" -> "12/265 MB"

    def done(self) -> None:
        if self.tty:
            sys.stdout.write("\r\033[K")
        ok(f"{self.label} ({time.perf_counter() - self.start:.1f}s)")
