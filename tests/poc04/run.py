"""Build and run the disposable P04.1 CrewAI compatibility check image."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]


def _run(args: list[str], *, timeout: int = 300) -> int:
    """Run one bounded Docker command and preserve its exit status."""
    try:
        completed = subprocess.run(args, cwd=ROOT, check=False, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"command failed: {type(exc).__name__}", file=sys.stderr)
        return 2
    return completed.returncode


def _stage(context: Path) -> None:
    """Copy this POC into a temporary context excluded from the repo ignore."""
    destination = context / "tests/poc04"
    destination.mkdir(parents=True)
    for source in Path(__file__).resolve().parent.iterdir():
        if source.name != "__pycache__":
            shutil.copy2(source, destination / source.name)


def main() -> int:
    """Build the P04.1 image and execute deterministic static/API checks."""
    image = f"poc04-{uuid4().hex}:check"
    check = [
        "sh",
        "-ec",
        "python -m pip check && "
        "PYTHONPYCACHEPREFIX=/tmp/pycache python -m compileall -q tests/poc04 && "
        "python -m ruff check --no-cache tests/poc04 && "
        "python -c 'from crewai.flow.flow import Flow, start; "
        "from poc04_harness import expected_checksum, EXPECTED_CHECKSUM; "
        "assert Flow and start and expected_checksum() == EXPECTED_CHECKSUM'",
    ]
    try:
        with tempfile.TemporaryDirectory(prefix="poc04-build-") as directory:
            context = Path(directory)
            _stage(context)
            if _run(
                [
                    "docker", "build", "--platform", "linux/amd64", "-t", image,
                    "-f", f"{directory}/tests/poc04/Dockerfile", directory,
                ]
            ):
                return 2
        return _run(
            [
                "docker", "run", "--rm", "--name", f"{image.replace(':', '-')}-run",
                "--read-only", "--tmpfs", "/tmp:rw,noexec,nosuid,nodev",
                "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                "--user", "65532:65532", "-e", "HOME=/tmp",
                "-e", "CREWAI_STORAGE_DIR=/tmp/crewai", image, *check,
            ],
            timeout=120,
        )
    finally:
        _run(["docker", "image", "rm", image], timeout=30)


if __name__ == "__main__":
    raise SystemExit(main())
