FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TOKENIZERS_PARALLELISM=false

WORKDIR /opt/image-automl

COPY infra/worker-requirements.txt /tmp/requirements.txt

# Install the CPU-only Torch pair explicitly, then install the remaining API
# and worker dependencies from the shared lock-style requirements list.
RUN pip install --no-cache-dir --only-binary=:all: \
      --index-url https://download.pytorch.org/whl/cpu \
      torch==2.9.1 torchvision==0.24.1 \
    && grep -Ev '^(torch|torchvision)==' /tmp/requirements.txt > /tmp/requirements-rest.txt \
    && pip install --no-cache-dir --only-binary=:all: -r /tmp/requirements-rest.txt \
    && pip install --no-cache-dir --only-binary=:all: uvicorn==0.56.0 reportlab==4.4.3

COPY apps/api/app ./app
COPY apps/api/alembic ./alembic
COPY apps/api/alembic.ini ./alembic.ini

RUN groupadd --system --gid 10001 imageautoml \
    && useradd --system --uid 10001 --gid 10001 --create-home --home-dir /home/imageautoml imageautoml \
    && mkdir -p /var/lib/clasviora \
    && chown -R imageautoml:imageautoml /opt/image-automl /var/lib/clasviora

USER 10001:10001

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
