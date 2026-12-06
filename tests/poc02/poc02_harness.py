"""Names and endpoint checks shared by the test-only POC02 runner and fixtures."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from uuid import uuid4

BOOTSTRAP_SERVERS = "kafka:9092"
DATABASE_URL_PATTERN = r"postgresql://poc02:([A-Za-z0-9_-]+)@postgres:5432/poc02"


@dataclass(frozen=True)
class Namespace:
    """Identify disposable resources created for a single probe."""

    project: str
    topic: str
    group: str
    schema: str


@dataclass(frozen=True)
class Runtime:
    """Hold verified test endpoints with credentials excluded from repr."""

    bootstrap_servers: str
    database_password: str = field(repr=False)


def new_namespace() -> Namespace:
    """Generate valid resource names independent of user environment."""
    prefix = f"poc02{uuid4().hex}"
    return Namespace(prefix, f"{prefix}-topic", f"{prefix}-group", f"{prefix}_schema")


def check_runtime(environment: Mapping[str, str]) -> Runtime:
    """Accept only the endpoint shape provisioned by the isolated runner."""
    bootstrap = environment.get("POC02_KAFKA_BOOTSTRAP_SERVERS")
    database = re.fullmatch(DATABASE_URL_PATTERN, environment.get("POC02_DATABASE_URL", ""))
    if bootstrap != BOOTSTRAP_SERVERS or database is None:
        raise RuntimeError("Use the isolated POC02 runner to configure Kafka and PostgreSQL")
    return Runtime(bootstrap, database[1])


def safe_output(output: str, *secrets: str) -> str:
    """Redact generated credentials before truncating command output."""
    cleaned = output
    for secret in filter(None, secrets):
        cleaned = cleaned.replace(secret, "[redacted]")
    if len(cleaned) > 4000:
        return f"{cleaned[:3980]}\n[output truncated]"
    return cleaned
