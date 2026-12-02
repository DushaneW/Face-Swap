# Using Face Swap from Python

Everything the CLI and the web app do goes through `faceswap.pipeline.Engine`. Models are downloaded on first use, as with the app.

## Photos

```python
from faceswap.media import read_image, write_image
from faceswap.pipeline import Engine, Settings, preset

engine = Engine()  # picks CUDA / DirectML / CPU; Engine(device="cpu") to force one
me = engine.build_identity([read_image("me1.jpg"), read_image("me2.jpg")])

out, faces = engine.swap_image(read_image("photo.jpg"), me, preset("best"))
write_image(out, "out.png")  # PNGs carry an "AI-generated" text chunk
```

`Settings` holds every option and validates them. A preset can be adjusted:

```python
settings = preset("balanced", keep_mouth=True, det_size=1024, watermark=False)
```

## Choosing faces

Faces are numbered left to right.

```python
settings = Settings(target_mode="selected", selected=(0, 2))       # only faces 0 and 2
settings = Settings(target_mode="largest")                         # the biggest face

ref = engine.build_identity([read_image("that_person.jpg")]).embedding
out, n = engine.swap_image(frame, me, Settings(target_mode="reference"), reference=ref)
```

A different person on each face:

```python
friend = engine.build_identity([read_image("friend.jpg")])
out, n = engine.swap_mapped(read_image("group.jpg"), {0: me, 1: friend}, Settings())
```

## Video

```python
from faceswap.pipeline import VideoRenderer

result = VideoRenderer(engine).render(
    "clip.mp4", "out.mp4", me, preset("balanced"),
    start=10.0, max_seconds=5,                   # optional segment
    on_progress=lambda p: print(f"{p.fraction:.0%} {p.fps:.1f} fps"),
)
print(result.frames, result.encoder)
```

The original audio is copied when FFmpeg is installed. `faceswap.media.ffmpeg.to_gif("out.mp4", "out.gif")` turns a result into a GIF.

## Errors

All errors derive from `faceswap.core.FaceSwapError` and carry a `code`:

| exception | code | when |
|---|---|---|
| `NoFaceError` | `no_source_face`, `no_target_face` | no usable face in a source or target |
| `BlockedContentError` | `blocked` | the content filter refused the input |
| `ImageTooLargeError` | `too_large` | image over 100 megapixels |
| `ModelError` | `model_download`, `models_missing` | download failed, or offline with a model missing |
| `VideoError` | `unreadable` | FFmpeg could not read or write a video |
