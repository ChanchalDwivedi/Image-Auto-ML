FROM python:3.12.14-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TOKENIZERS_PARALLELISM=false

RUN groupadd --system --gid 10001 clasviora \
    && useradd --system --uid 10001 --gid 10001 --create-home --home-dir /home/clasviora clasviora

WORKDIR /opt/clasviora
COPY infra/worker-requirements.txt /tmp/worker-requirements.txt

# Keep the approved CPU-only Torch/Torchvision pair separate from PyPI so a
# future build cannot silently pull CUDA wheels.
RUN pip install --no-cache-dir --only-binary=:all: \
      --index-url https://download.pytorch.org/whl/cpu \
      torch==2.9.1 torchvision==0.24.1 \
    && grep -Ev '^(torch|torchvision)==' /tmp/worker-requirements.txt > /tmp/worker-requirements-rest.txt \
    && pip install --no-cache-dir --only-binary=:all: -r /tmp/worker-requirements-rest.txt

COPY apps/api/app ./app
COPY infra/litert-requirements.txt /tmp/litert-requirements.txt
RUN python -m venv --system-site-packages /opt/litert-venv \
    && /opt/litert-venv/bin/pip install --no-cache-dir --only-binary=:all: -r /tmp/litert-requirements.txt \
    && /opt/litert-venv/bin/pip install --no-cache-dir --no-deps --force-reinstall torchao==0.14.1
RUN mkdir -p /var/lib/clasviora \
    && chown -R clasviora:clasviora /opt/clasviora /var/lib/clasviora

USER 10001:10001
ENV CLASVIORA_STORAGE_ROOT=/var/lib/clasviora
ENV LITERT_TORCH_PYTHON=/opt/litert-venv/bin/python

CMD ["celery", "-A", "app.worker.celery_app:celery_app", "worker", "--loglevel=INFO", "--concurrency=1", "--prefetch-multiplier=1"]
