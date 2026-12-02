from __future__ import annotations


class FaceSwapError(Exception):
    code = "internal"

    def __init__(self, message: str = "", *, code: str | None = None):
        super().__init__(message or self.code)
        if code:
            self.code = code


class NoFaceError(FaceSwapError):
    def __init__(self, where: str = "target"):
        super().__init__(f"no face in {where}", code="no_source_face" if where == "source" else "no_target_face")
        self.where = where


class BlockedContentError(FaceSwapError):
    code = "blocked"


class ImageTooLargeError(FaceSwapError):
    code = "too_large"


class ModelError(FaceSwapError):
    code = "model_download"


class VideoError(FaceSwapError):
    code = "unreadable"
