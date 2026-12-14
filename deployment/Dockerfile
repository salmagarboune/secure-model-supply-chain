
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    MODEL_PATH=/models/fashion_cnn.safetensors

WORKDIR /app

# Install CPU-only PyTorch.
RUN pip install --no-cache-dir \
    torch==2.15.0+cpu \
    --index-url https://download.pytorch.org/whl/cpu

COPY deployment/requirements-runtime.txt /app/requirements.txt

# Install pinned runtime dependencies.
RUN pip install --no-cache-dir -r /app/requirements.txt \
    && pip check

# Apply available operating system security updates.
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

# Remediate the reported wheel vulnerability if installed.
RUN if pip show wheel > /dev/null 2>&1; then \
        pip install --no-cache-dir wheel==0.46.2; \
    fi \
    && pip check

COPY src/model.py /app/model.py
COPY deployment/inference_server.py /app/inference_server.py

RUN groupadd --gid 10001 inference \
    && useradd --uid 10001 --gid 10001 \
       --no-create-home inference \
    && mkdir -p /models

USER 10001:10001

EXPOSE 8080

CMD ["uvicorn", "inference_server:app", \
     "--host", "0.0.0.0", \
     "--port", "8080", \
     "--workers", "1"]
