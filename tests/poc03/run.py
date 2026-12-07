"""Run the POC03 real-service acceptance probe in disposable resources."""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from secrets import token_urlsafe
from types import FrameType
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
JAEGER_IMAGE = "jaegertracing/all-in-one:1.57@sha256:f1f9682412cfca7a2d4c3f612f8eb79216222ca791589b04485d71a0b6bc80b9"
_DATABASE_URL = re.compile(r"(postgresql://poc03:)[^@\s]+(@postgres:5432/poc03)")


def safe_output(output: str, *secrets: str) -> str:
    """Redact credentials and bound runner diagnostics before printing."""
    cleaned = _DATABASE_URL.sub(r"\1[redacted]\2", output)
    for secret in filter(None, secrets):
        cleaned = cleaned.replace(secret, "[redacted]")
    if len(cleaned) > 4000:
        return f"{cleaned[:3980]}\n[output truncated]"
    return cleaned


def _run(args: list[str], env: dict[str, str], timeout: int, *, show: bool = False) -> int:
    try:
        result = subprocess.run(
            args, cwd=ROOT, env=env, timeout=timeout, check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"command failed: {type(exc).__name__}", file=sys.stderr)
        return 2
    output = safe_output(
        result.stdout or "",
        env.get("POSTGRES_PASSWORD", ""),
        env.get("DJANGO_SECRET_KEY", ""),
        env.get("POC03_DATABASE_URL", ""),
    )
    if show:
        print(output, end="")
    elif result.returncode:
        print(output[-4000:], file=sys.stderr, end="")
    return result.returncode


def _stage(context: Path) -> None:
    shutil.copytree(ROOT / "backend/telemetry", context / "backend/telemetry",
                    ignore=shutil.ignore_patterns("__pycache__"))
    destination = context / "tests/poc03"
    destination.mkdir(parents=True)
    for source in Path(__file__).resolve().parent.iterdir():
        if source.name == "__pycache__":
            continue
        shutil.copy2(source, destination / source.name)


def _stop(_signum: int, _frame: FrameType | None) -> None:
    raise KeyboardInterrupt


def main() -> int:
    project = f"poc03{uuid4().hex}"
    image = f"{project}-check:local"
    jaeger = f"{project}-jaeger"
    check = f"{project}-check"
    password = token_urlsafe(24)
    env = {key: value for key, value in os.environ.items() if not key.startswith("COMPOSE_")}
    env.update(
        POSTGRES_DB="poc03", POSTGRES_USER="poc03", POSTGRES_PASSWORD=password,
        KAFKA_KRAFT_CLUSTER_ID=token_urlsafe(16), DJANGO_SECRET_KEY=token_urlsafe(24),
    )
    compose = ["docker", "compose", "--env-file", "/dev/null", "-f", "compose.yml", "-p", project]
    status = 2
    try:
        with tempfile.TemporaryDirectory(prefix="poc03-build-") as directory:
            _stage(Path(directory))
            if _run(["docker", "build", "--platform", "linux/amd64", "-t", image,
                     "-f", f"{directory}/tests/poc03/Dockerfile", directory], env, 300, show=True):
                return 2
        if _run([*compose, "up", "-d", "--wait", "--wait-timeout", "180", "postgres", "kafka"], env, 210, show=True):
            return 2
        network = f"{project}_runtime"
        if _run(["docker", "run", "-d", "--name", jaeger, "--network", network,
                 "--network-alias", "jaeger",
                 "--read-only", "--tmpfs", "/tmp:rw,noexec,nosuid,nodev",
                 "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                 JAEGER_IMAGE, "--memory.max-traces=10000"], env, 30, show=True):
            return 2
        if _run(["docker", "run", "--rm", "--name", check, "--network", network,
                 "--read-only", "--tmpfs", "/tmp:rw,noexec,nosuid,nodev",
                 "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                 "--user", "65532:65532", "-e", "POC03_DATABASE_URL",
                 "-e", "POC03_KAFKA_BOOTSTRAP_SERVERS", "-e", "POC03_JAEGER_QUERY",
                 "-e", "POC03_OTLP_ENDPOINT", image,
                 "sh", "-ec", "python -m pip check && PYTHONPYCACHEPREFIX=/tmp/pycache python -m compileall -q backend/telemetry tests/poc03 && python -m ruff check --no-cache backend/telemetry tests/poc03 && python -m pytest -vv -s -p no:cacheprovider --tb=short tests/poc03"],
                {**env, "POC03_DATABASE_URL": f"postgresql://poc03:{password}@postgres:5432/poc03",
                 "POC03_KAFKA_BOOTSTRAP_SERVERS": "kafka:9092", "POC03_JAEGER_QUERY": "http://jaeger:16686",
                 "POC03_OTLP_ENDPOINT": "http://jaeger:4317"}, 180, show=True):
            return 1
        status = 0
    finally:
        _run(["docker", "rm", "-f", jaeger], env, 20)
        _run([*compose, "down", "--volumes", "--timeout", "10"], env, 60, show=True)
        _run(["docker", "image", "rm", image], env, 20)
    return status


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _stop)
    raise SystemExit(main())
