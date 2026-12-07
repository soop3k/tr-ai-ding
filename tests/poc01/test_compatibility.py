"""P01.1 compatibility checks for Django, PostgreSQL, and python-outbox-core."""

from __future__ import annotations

import inspect
from python_outbox_core import IEventPublisher, IOutboxRepository

from tests.poc01.harness import runtime_versions


def test_django_can_boot_against_postgresql() -> None:
    """Boot Django and record the exact runtime versions used by P01.1."""
    versions = runtime_versions()

    print(
        "POC01 versions: "
        f"python={versions.python} "
        f"django={versions.django} "
        f"psycopg={versions.psycopg} "
        f"postgres={versions.postgresql} "
        f"python-outbox-core={versions.python_outbox_core}"
    )
    assert versions.django == "5.2.20"
    assert versions.postgresql.startswith("PostgreSQL 16.")
    assert versions.python_outbox_core == "0.1.0"


def test_outbox_exposes_storage_and_publication_contracts() -> None:
    """Verify the approved package exposes persistence and publisher interfaces."""
    repository_methods = {
        name
        for name, member in inspect.getmembers(IOutboxRepository, inspect.isfunction)
        if not name.startswith("_")
    }
    publisher_methods = {
        name
        for name, member in inspect.getmembers(IEventPublisher, inspect.isfunction)
        if not name.startswith("_")
    }

    assert repository_methods >= {
        "add_event",
        "get_unpublished",
        "mark_published",
        "count_unpublished",
    }
    assert publisher_methods == {"publish"}


def test_outbox_repository_does_not_require_delayed_retry() -> None:
    """MVP-0 retries unpublished records without an availability timestamp."""
    get_unpublished = inspect.signature(IOutboxRepository.get_unpublished)

    assert "available_at" not in get_unpublished.parameters
    assert "limit" in get_unpublished.parameters
    assert "offset" in get_unpublished.parameters
