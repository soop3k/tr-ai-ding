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
    shutil.copytree(ROOT / "backend/diagnostics", context / "backend/diagnostics",
                    ignore=shutil.ignore_patterns("__pycache__"))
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
        "PYTHONPYCACHEPREFIX=/tmp/pycache python -m compileall -q backend/diagnostics tests/poc04 && "
        "python -m ruff check --no-cache backend/diagnostics tests/poc04 && "
        "python -c 'from crewai.flow.flow import Flow, start; "
        "from poc04_harness import expected_checksum, EXPECTED_CHECKSUM; "
        "assert Flow and start and expected_checksum() == EXPECTED_CHECKSUM' && "
        "python -c 'import test_flow_contract as t; "
        "t.test_valid_diagnostic_returns_deterministic_checksum_and_step_evidence(); "
        "t.test_flow_is_a_crewai_flow_without_llm_or_provider_configuration(); "
        "t.test_kickoff_persists_terminal_outcome_in_serializable_flow_state(); "
        "t.test_outcome_extraction_accepts_object_and_mapping_state(); "
        "t.test_controlled_failure_is_terminal_and_sanitized(); "
        "t.test_timeout_is_bounded_terminal_and_has_no_success_fields()'",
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
