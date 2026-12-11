from __future__ import annotations

import ast
import importlib
import subprocess
import sys
from pathlib import Path

import pytest


pytestmark = pytest.mark.architecture

BACKEND = Path(__file__).resolve().parents[2]


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_diagnostic_flow_is_importable_without_web_or_persistence_layers() -> None:
    module = importlib.import_module("diagnostics.flow")
    modules = imported_modules(BACKEND / "diagnostics" / "flow.py")

    assert module.EXPECTED_CHECKSUM
    assert not any(name == "django" or name.startswith("django.") for name in modules)
    assert not any(name.startswith(prefix) for name in modules for prefix in ("jobs", "messaging"))


def test_consumer_adapter_does_not_cross_into_orm_or_http_layers() -> None:
    importlib.import_module("messaging.consumer")
    modules = imported_modules(BACKEND / "messaging" / "consumer.py")

    forbidden = {"django", "jobs", "jobs.models", "jobs.worker", "rest_framework"}
    assert not any(name in forbidden or name.startswith("django.") for name in modules)


def test_application_layer_does_not_import_presentation_or_worker_adapters() -> None:
    importlib.import_module("jobs.application")
    modules = imported_modules(BACKEND / "jobs" / "application.py")

    assert not any(
        name == "jobs.presentation" or name.startswith("jobs.presentation.") for name in modules
    )
    assert not any(name == "jobs.worker" or name.startswith("jobs.worker.") for name in modules)


def test_lease_maintenance_command_import_does_not_load_worker_or_crewai() -> None:
    probe = """
import sys
from importlib.abc import MetaPathFinder

class ForbidWorkerRuntime(MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "jobs.worker" or fullname == "crewai" or fullname.startswith("crewai."):
            raise AssertionError(f"Maintenance startup imported {fullname}")

sys.meta_path.insert(0, ForbidWorkerRuntime())

import django
django.setup()
from jobs.management.commands.reap_expired_leases import Command
assert callable(Command.handle)
"""
    result = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
