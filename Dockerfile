FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATA_DIR=/home/user/app/runtime \
    DATABASE_PATH=/home/user/app/runtime/tracerag.db \
    CHROMA_PATH=/home/user/app/runtime/chroma \
    TESSERACT_CMD=/usr/bin/tesseract

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        libgomp1 \
        tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 user
WORKDIR /home/user/app

COPY --chown=user:user requirements.txt ./requirements.txt
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

COPY --chown=user:user backend ./backend
COPY --chown=user:user models ./models

USER user

# Cache the compact local embedding checkpoint in the Docker image.
RUN python -c "from fastembed import TextEmbedding; next(iter(TextEmbedding(model_name='BAAI/bge-small-en-v1.5').embed(['warmup'])))"

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl --fail http://localhost:7860/health/live || exit 1

CMD ["python", "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "7860"]

