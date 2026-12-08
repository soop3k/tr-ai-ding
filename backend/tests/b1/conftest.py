from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen

import pytest
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from testcontainers.core.config import ConnectionMode, testcontainers_config
from testcontainers.core.container import DockerContainer
from testcontainers.kafka import KafkaContainer
from testcontainers.postgres import PostgresContainer


class AsyncBoundary:
    """One-shot rendezvous for an async call, such as marking an ACKed outbox row."""

    def __init__(self, timeout: float = 10) -> None:
        self._reached = asyncio.Event()
        self._released = asyncio.Event()
        self._timeout = timeout

    async def pause(self) -> None:
        self._reached.set()
        await asyncio.wait_for(self._released.wait(), timeout=self._timeout)

    async def wait_until_reached(self) -> None:
        await asyncio.wait_for(self._reached.wait(), timeout=self._timeout)

    def release(self) -> None:
        self._released.set()


class ThreadBoundary:
    """One-shot rendezvous for a synchronous call running in a worker thread."""

    def __init__(self, timeout: float = 10) -> None:
        self._reached = Event()
        self._released = Event()
        self._timeout = timeout

    def pause(self) -> None:
        self._reached.set()
        if not self._released.wait(self._timeout):
            raise TimeoutError("Thread did not receive a release signal")

    def wait_until_reached(self) -> None:
        if not self._reached.wait(self._timeout):
            raise TimeoutError("Thread did not reach the boundary")

    def release(self) -> None:
        self._released.set()


@pytest.fixture
def async_boundary() -> Iterator[AsyncBoundary]:
    boundary = AsyncBoundary()
    yield boundary
    boundary.release()


@pytest.fixture
def thread_boundary() -> Iterator[ThreadBoundary]:
    boundary = ThreadBoundary()
    yield boundary
    boundary.release()


@contextmanager
def local_container(container: DockerContainer, *ports: int) -> Iterator[DockerContainer]:
    for port in ports:
        # Docker chooses an ephemeral host port and publishes it only on loopback.
        container.ports[port] = ("127.0.0.1", None)
    with pytest.MonkeyPatch.context() as patch:
        # backend-check shares host networking, so map through the Docker host's loopback.
        patch.setattr(testcontainers_config, "connection_mode_override", ConnectionMode.docker_host)
        try:
            container.start()
            yield container
        finally:
            container.stop()


@pytest.fixture
def interrupt_service() -> Callable[[DockerContainer], AbstractContextManager[None]]:
    @contextmanager
    def interrupt(container: DockerContainer) -> Iterator[None]:
        running = container.get_wrapped_container()
        running.pause()
        try:
            yield
        finally:
            running.unpause()

    return interrupt


@pytest.fixture
def b1_postgres() -> Iterator[str]:
    """Fresh migrated database URL for the application process under test."""
    postgres = PostgresContainer(
        "postgres:16.6-alpine@sha256:1d04b9ba1d4996401f2552b51beda8187f175c0645c091e4781134fc9c9a3eef",
        username="b1_test",
        password="b1_test",
        dbname="b1_test",
    )
    with local_container(postgres, 5432):
        database_url = postgres.get_connection_url(driver=None)
        subprocess.run(
            [sys.executable, "manage.py", "migrate", "--noinput", "--verbosity=0"],
            cwd=Path(__file__).resolve().parents[2],
            env={**os.environ, "DATABASE_URL": database_url},
            check=True,
            timeout=30,
        )
        yield database_url


@dataclass(frozen=True)
class KafkaService:
    container: KafkaContainer
    bootstrap_servers: str

    async def create_topic(self, name: str, *, partitions: int = 1) -> None:
        admin = AIOKafkaAdminClient(bootstrap_servers=self.bootstrap_servers)
        async with asyncio.timeout(10):
            try:
                await admin.start()
                await admin.create_topics([NewTopic(name, partitions, replication_factor=1)])
            finally:
                await admin.close()


@pytest.fixture
def b1_kafka() -> Iterator[KafkaService]:
    """Dedicated KRaft broker for broker interruptions and client restarts."""
    # Testcontainers 4.9 derives the KRaft version from the image tag.
    kafka = (
        KafkaContainer("confluentinc/cp-kafka:7.6.0")
        .with_kraft()
        .with_env("KAFKA_AUTO_CREATE_TOPICS_ENABLE", "false")
    )
    with local_container(kafka, kafka.port):
        yield KafkaService(kafka, kafka.get_bootstrap_server())


def http_url(container: DockerContainer, port: int) -> str:
    return f"http://{container.get_container_host_ip()}:{container.get_exposed_port(port)}"


def wait_for_http(url: str, *, timeout: float = 45) -> None:
    deadline = monotonic() + timeout
    while True:
        try:
            with urlopen(url, timeout=min(max(deadline - monotonic(), 0.001), 1)):
                return
        except (URLError, ConnectionError, TimeoutError) as exc:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError(f"Service did not become ready at {url}") from exc
            sleep(min(0.2, remaining))


@dataclass(frozen=True)
class JaegerService:
    container: DockerContainer
    query_url: str
    otlp_url: str


@pytest.fixture
def b1_jaeger() -> Iterator[JaegerService]:
    """Disposable disk-backed Jaeger with query and OTLP endpoints."""
    jaeger = DockerContainer(
        "jaegertracing/all-in-one:1.62.0@sha256:836e9b69c88afbedf7683ea7162e179de63b1f981662e83f5ebb68badadc710f"
    )
    jaeger.with_env("COLLECTOR_OTLP_ENABLED", "true")
    jaeger.with_env("SPAN_STORAGE_TYPE", "badger")
    jaeger.with_env("BADGER_EPHEMERAL", "false")
    jaeger.with_env("BADGER_DIRECTORY_VALUE", "/tmp/badger/data")
    jaeger.with_env("BADGER_DIRECTORY_KEY", "/tmp/badger/key")
    jaeger.with_env("BADGER_SPAN_STORE_TTL", "168h")
    with local_container(jaeger, 16686, 4318):
        query_url = http_url(jaeger, 16686)
        wait_for_http(f"{query_url}/api/services")
        yield JaegerService(jaeger, query_url, http_url(jaeger, 4318))


@dataclass(frozen=True)
class LokiService:
    container: DockerContainer
    url: str


@pytest.fixture
def b1_loki() -> Iterator[LokiService]:
    """Real Loki query/push endpoints using the repository retention configuration."""
    config = Path(__file__).resolve().parents[3] / "monitoring/loki/config.yml"
    loki = (
        DockerContainer(
            "grafana/loki:3.3.2@sha256:8af2de1abbdd7aa92b27c9bcc96f0f4140c9096b507c77921ffddf1c6ad6c48f"
        )
        .with_env("B1_LOKI_CONFIG", config.read_text(encoding="utf-8"))
        .with_kwargs(
            entrypoint=[
                "/bin/sh",
                "-ec",
                'printf "%s" "$B1_LOKI_CONFIG" > /tmp/loki.yml; '
                "exec /usr/bin/loki -config.file=/tmp/loki.yml",
            ]
        )
    )
    with local_container(loki, 3100):
        url = http_url(loki, 3100)
        wait_for_http(f"{url}/ready")
        yield LokiService(loki, url)
