from __future__ import annotations

from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from faceswap.face.alignment import ARCFACE_128, paste_back, warp_face
from faceswap.face.types import Face
from faceswap.models.runtime import SessionPool
from faceswap.processors.color import match_color
from faceswap.processors.masks import DEFAULT_REGIONS, MaskBuilder

# masks run next to the swap; separate sessions get separate CUDA streams
_MASK_WORKERS = ThreadPoolExecutor(max_workers=2, thread_name_prefix="faceswap-mask")


class FaceSwapper:
    MODEL = "inswapper_128_fp16"
    TILE = 128
    BOOST_LEVELS = (1, 2, 4)  # 128, 256, 512 px

    def __init__(self, pool: SessionPool, masks: MaskBuilder):
        self.pool = pool
        self.masks = masks
        self._emap: np.ndarray | None = None

    def emap(self) -> np.ndarray:
        # ArcFace -> inswapper latent projection, stored as the last 512x512 initializer
        if self._emap is None:
            cache = self.pool.store.root / "inswapper_emap.npy"
            if cache.is_file():
                self._emap = np.load(cache)
            else:
                import onnx
                from onnx import numpy_helper

                model = onnx.load(str(self.pool.store.ensure(self.MODEL)))
                arrays = (numpy_helper.to_array(init) for init in reversed(model.graph.initializer))
                emap = next(a for a in arrays if a.shape == (512, 512))
                self._emap = emap.astype(np.float32)
                np.save(cache, self._emap)
        return self._emap

    def latent(self, embedding: np.ndarray) -> np.ndarray:
        lat = embedding.reshape(1, -1) @ self.emap()
        return (lat / np.linalg.norm(lat)).astype(np.float32)

    def _run_tiles(self, tiles: np.ndarray, latent: np.ndarray) -> np.ndarray:
        session = self.pool.get(self.MODEL)
        types = {i.name: (np.float16 if "float16" in i.type else np.float32) for i in session.get_inputs()}
        out = []
        for tile in tiles:
            x = tile[:, :, ::-1].astype(np.float32).transpose(2, 0, 1)[None] / 255.0
            y = session.run(None, {"target": x.astype(types["target"]), "source": latent.astype(types["source"])})[0][0]
            # fp16 model occasionally overflows
            y = np.nan_to_num(y.astype(np.float32), nan=0.0, posinf=1.0, neginf=0.0)
            out.append((y.transpose(1, 2, 0)[:, :, ::-1] * 255).clip(0, 255))
        return np.stack(out)

    def swap(
        self,
        frame: np.ndarray,
        target: Face,
        latent: np.ndarray,
        *,
        boost: int = 2,
        occlusion: bool = False,
        regions: Sequence[str] | None = DEFAULT_REGIONS,
        color_fix: bool = True,
        mask_blur: float = 0.3,
    ) -> np.ndarray:
        f = boost if boost in self.BOOST_LEVELS else 2
        tile, size = self.TILE, self.TILE * f
        crop, matrix = warp_face(frame, target.kps, ARCFACE_128 * f, size)

        mask_job = _MASK_WORKERS.submit(self.masks.build, crop, blur=mask_blur, regions=regions, occlusion=occlusion)

        # pixel boost: space-to-depth into f*f 128px tiles, swap each, interleave back
        tiles = crop.reshape(tile, f, tile, f, 3).transpose(1, 3, 0, 2, 4).reshape(f * f, tile, tile, 3)
        swapped = self._run_tiles(tiles, latent)
        swapped = swapped.reshape(f, f, tile, tile, 3).transpose(2, 0, 3, 1, 4).reshape(size, size, 3).astype(np.uint8)

        mask = mask_job.result()
        if color_fix:
            swapped = match_color(swapped, crop, mask)
        return paste_back(frame, swapped, mask, matrix)
