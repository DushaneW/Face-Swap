# NVIDIA GPU image. Run with the NVIDIA Container Toolkit:
#   docker build -t faceswap .
#   docker run --gpus all -p 7860:7860 -v faceswap-data:/data faceswap
# CUDA and cuDNN come from the onnxruntime-gpu wheels; the host only needs the NVIDIA driver.
FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir ".[cuda]" \
 && useradd --create-home --uid 1000 faceswap \
 && mkdir /data && chown faceswap /data
USER faceswap

ENV FACESWAP_HOME=/data \
    FACESWAP_MODELS_DIR=/data/models \
    FACESWAP_HOST=0.0.0.0 \
    FACESWAP_OPEN_BROWSER=false
VOLUME ["/data"]
EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/api/health')"
CMD ["faceswap", "serve"]
