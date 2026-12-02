from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("faceswap")
except PackageNotFoundError:  # running from a source checkout without install
    __version__ = "0.3.0"

__all__ = ["__version__"]
