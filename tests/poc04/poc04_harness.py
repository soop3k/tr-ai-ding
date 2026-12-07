"""P04.1 contract constants shared by the later POC04 test harness."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any

INPUT_TEXT = "traiding-mvp0"
EXPECTED_CHECKSUM = "924d68c19e8c2fbfe8db72d7c7093db3c52ce0b136f76e71b3b563360d9326e5"
CREWAI_VERSION = "1.15.50"


def expected_checksum() -> str:
    """Return the approved checksum for the deterministic diagnostic input."""
    return hashlib.sha256(INPUT_TEXT.encode("utf-8")).hexdigest()


def validate_success_result(result: Mapping[str, Any]) -> None:
    """Validate the minimal structured success contract without running a Flow."""
    if result.get("check") != "SHA256":
        raise ValueError("result.check must be SHA256")
    if result.get("checksum") != EXPECTED_CHECKSUM:
        raise ValueError("result.checksum does not match the approved input")


def sanitize_error(error: BaseException) -> str:
    """Return a fixed, secret-safe error category for future POC04 outcomes."""
    del error
    return "FLOW_STEP_FAILED"
