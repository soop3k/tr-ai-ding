"""Run POC02 in a disposable Compose project using the A1 service definitions."""

import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from secrets import token_urlsafe
from types import FrameType

from poc02_harness import BOOTSTRAP_SERVERS, new_namespace, safe_output

ROOT = Path(__file__).resolve().parents[2]


def _stage_context(context: Path) -> None:
    for source in (
        ROOT / "backend/requirements/base.txt",
        ROOT / "backend/requirements/dev.txt",
        ROOT / "backend/pyproject.toml",
        *Path(__file__).resolve().parent.glob("*.py"),
        ROOT / "tests/poc02/Dockerfile",
        ROOT / "tests/poc02/requirements.txt",
    ):
        target = context / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def _command(
    phase: str,
    args: list[str],
    env: dict[str, str],
    timeout: int,
    *,
    show_output: bool = False,
    expected_output: str | None = None,
) -> int:
    secrets = (env["POSTGRES_PASSWORD"], env["DJANGO_SECRET_KEY"])
    with tempfile.TemporaryFile() as output:
        try:
            result = subprocess.run(
                args,
                env=env,
                cwd=ROOT,
                stdout=output,
                stderr=subprocess.STDOUT,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            print(f"{phase}: {type(exc).__name__}", file=sys.stderr)
            return 2

        output.seek(0)
        rendered_output = safe_output(output.read(8192).decode(errors="replace"), *secrets)
        if show_output or result.returncode:
            print(rendered_output, end="", flush=True)
        if result.returncode:
            print(f"{phase}: exit {result.returncode}", file=sys.stderr)
        elif expected_output is not None and rendered_output.strip() != expected_output:
            print(
                f"{phase}: expected exactly {expected_output!r}, "
                f"got {rendered_output.strip()!r}",
                file=sys.stderr,
            )
            return 1
        return result.returncode


def _interrupt(_signum: int, _frame: FrameType | None) -> None:
    raise KeyboardInterrupt


def main() -> int:
    """Provision services, run checks, and remove resources owned by this invocation."""
    namespace = new_namespace()
    project = namespace.project
    image = f"{project}-check:local"
    container = f"{project}-check"
    password = token_urlsafe(24)
    env = {name: value for name, value in os.environ.items() if not name.startswith("COMPOSE_")}
    env.update(
        POSTGRES_DB="poc02",
        POSTGRES_USER="poc02",
        POSTGRES_PASSWORD=password,
        KAFKA_KRAFT_CLUSTER_ID=token_urlsafe(16),
        DJANGO_SECRET_KEY=token_urlsafe(24),
        POC02_DATABASE_URL=f"postgresql://poc02:{password}@postgres:5432/poc02",
        POC02_KAFKA_BOOTSTRAP_SERVERS=BOOTSTRAP_SERVERS,
    )
    compose = ["docker", "compose", "--env-file", "/dev/null", "-f", "compose.yml", "-p", project]
    print(f"POC02 project {project}", flush=True)

    if _command(
        "Docker prerequisite",
        ["docker", "info", "--format", "{{.ServerVersion}}"],
        env,
        15,
        show_output=True,
    ):
        return 2
    if _command("Compose prerequisite", [*compose, "config", "--quiet"], env, 15):
        return 2

    runtime_started = False
    check_started = False
    image_built = False
    status = 2
    try:
        with tempfile.TemporaryDirectory(prefix="poc02-build-") as directory:
            context = Path(directory)
            _stage_context(context)
            build = [
                "docker",
                "build",
                "--platform",
                "linux/amd64",
                "-t",
                image,
                "-f",
                str(context / "tests/poc02/Dockerfile"),
                directory,
            ]
            if _command("Check image build", build, env, 240):
                return 2
            image_built = True

        runtime_started = True
        if _command(
            "Kafka/PostgreSQL readiness",
            [*compose, "up", "-d", "--wait", "--wait-timeout", "160", "postgres", "kafka"],
            env,
            180,
        ):
            return 2
        kafka_version = [
            *compose,
            "exec",
            "-T",
            "kafka",
            "/opt/kafka/bin/kafka-topics.sh",
            "--version",
        ]
        if _command(
            "Kafka release",
            kafka_version,
            env,
            15,
            show_output=True,
            expected_output="3.9.0",
        ):
            return 2

        check_started = True
        status = _command(
            "POC02 checks",
            [
                "docker",
                "run",
                "--rm",
                "--name",
                container,
                "--network",
                f"{project}_runtime",
                "--read-only",
                "--tmpfs",
                "/tmp:rw,noexec,nosuid,nodev",
                "--cap-drop",
                "ALL",
                "--security-opt",
                "no-new-privileges",
                "--env",
                "POC02_DATABASE_URL",
                "--env",
                "POC02_KAFKA_BOOTSTRAP_SERVERS",
                image,
                "sh",
                "-ec",
                "python -m pip --no-cache-dir check && "
                "PYTHONPYCACHEPREFIX=/tmp/pycache python -m compileall -q tests/poc02 && "
                "python -m ruff check --no-cache --config backend/pyproject.toml tests/poc02 && "
                "python -m pytest -vv -s -p no:cacheprovider --tb=short "
                "--show-capture=no tests/poc02",
            ],
            env,
            150,
            show_output=True,
        )
    except KeyboardInterrupt:
        print("POC02 interrupted", file=sys.stderr)
        status = 2
    finally:
        if check_started:
            # --rm handles normal completion. Address only the generated name on interruption.
            try:
                subprocess.run(
                    ["docker", "rm", "-f", container],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                print(f"Check container cleanup: {type(exc).__name__}", file=sys.stderr)
                status = 2
        if runtime_started and _command(
            "Project cleanup",
            [*compose, "down", "--volumes", "--timeout", "10"],
            env,
            60,
        ):
            status = 2
        if image_built and _command("Image cleanup", ["docker", "image", "rm", image], env, 20):
            status = 2
    return status


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _interrupt)
    raise SystemExit(main())
