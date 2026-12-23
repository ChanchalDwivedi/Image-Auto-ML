import os
import secrets
import sys
from pathlib import Path
from contextlib import redirect_stderr, redirect_stdout

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

root = Path(__file__).resolve().parents[1]
env = {}
for line in (root / "apps/api/.env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip().strip('"')
env.update(os.environ)
admin_url = env["TEST_DATABASE_ADMIN_URL"]
password = secrets.token_urlsafe(24)
with create_engine(admin_url.replace("postgresql://", "postgresql+psycopg://", 1)).begin() as connection:
    quoted = connection.execute(text("select quote_literal(:password)"), {"password": password}).scalar_one()
    connection.execute(text(f"alter role phase08_worker_local password {quoted}"))
worker_url = make_url(admin_url).set(username="phase08_worker_local", password=password)
env["WORKER_DATABASE_URL"] = worker_url.render_as_string(hide_password=False).replace("postgresql://", "postgresql+psycopg://", 1)
env["CLASVIORA_STORAGE_ROOT"] = str(root / ".local" / "clasviora-storage")
env["CLASVIORA_WEIGHTS_MOBILENETV3_LARGE"] = str(root / ".local" / "phase04-training-smoke" / "MobileNetV3-Large" / "MobileNetV3-Large-best.pt")
env["CLASVIORA_WEIGHTS_RESNET50"] = str(root / ".local" / "phase04-training-smoke" / "ResNet50" / "ResNet50-best.pt")
os.environ.update(env)
os.chdir(root / "apps/api")
sys.argv = ["celery", "-A", "app.worker.celery_app", "worker", "--pool=solo", "--loglevel=INFO"]
from app.worker.celery_app import celery_app
with (root / ".local" / "phase971-worker.log").open("a", encoding="utf-8") as log, redirect_stdout(log), redirect_stderr(log):
    celery_app.worker_main(argv=["worker", "--pool=solo", "--loglevel=INFO", "--hostname=phase973@%h"])
