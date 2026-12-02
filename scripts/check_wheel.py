"""Fail if the built wheel is missing the web UI or the typing marker."""

import sys
import zipfile
from pathlib import Path

REQUIRED = ["faceswap/py.typed", "faceswap/web/index.html", "faceswap/web/js/main.js", "faceswap/web/css/tokens.css"]

wheels = list(Path(sys.argv[1] if len(sys.argv) > 1 else "dist").glob("*.whl"))
if len(wheels) != 1:
    sys.exit(f"expected one wheel, found {len(wheels)}")
names = set(zipfile.ZipFile(wheels[0]).namelist())
missing = [n for n in REQUIRED if n not in names]
unwanted = [n for n in names if n.endswith(".onnx") or n.startswith("tests/")]
if missing or unwanted:
    sys.exit(f"missing: {missing}  unwanted: {unwanted}")
print(f"{wheels[0].name}: {len(names)} files, ok")
