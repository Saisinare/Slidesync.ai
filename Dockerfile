# 1) build the React app
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
# --ignore-scripts: kokoro-js pulls in onnxruntime-node, whose install script downloads
# CUDA binaries (and fails). The browser bundle only uses onnxruntime-web, so skip it.
RUN npm ci --no-audit --no-fund --ignore-scripts
COPY frontend/ ./
RUN npm run build

# 2) FastAPI backend that also serves the built app
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    OMP_NUM_THREADS=1 FRONTEND_DIST=/app/frontend/dist
# espeak-ng: fallback voice; DejaVu fonts: slide preview images
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install -r requirements.txt
COPY backend/tts.py .
RUN python tts.py            # bake the Kokoro model (~115 MB) into the image
COPY backend/main.py backend/slide_images.py ./
COPY --from=web /web/dist /app/frontend/dist
RUN useradd -m app && mkdir -p static/slides static/audio && chown -R app /app
USER app
EXPOSE 8000
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
