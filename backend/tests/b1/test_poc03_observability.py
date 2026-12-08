from __future__ import annotations

import json
import os
from collections.abc import Callable
from contextlib import closing
from datetime import datetime
from pathlib import Path
from time import monotonic, sleep, time_ns
from typing import TypeVar
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import docker
import pytest
import yaml
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from testcontainers.core.container import DockerContainer

from tests.b1.conftest import http_url, local_container, wait_for_http

pytestmark = pytest.mark.integration
T = TypeVar("T")
HOUR_NS = 3600 * 10**9
PROMTAIL_IMAGE = (
    "grafana/promtail:3.3.2@sha256:cb4990801ec58975c5e231057c2bcf204c85fac428eec65ad66e0016c64b9608"
)


def eventually(probe: Callable[[], T], *, timeout: float = 25) -> T:
    deadline = monotonic() + timeout
    while True:
        try:
            result = probe()
            if result:
                return result
        except (URLError, TimeoutError):
            if monotonic() >= deadline:
                raise
        if monotonic() >= deadline:
            pytest.fail(f"{probe.__name__} returned no evidence within {timeout}s")
        sleep(0.25)


def get_json(url: str, *, timeout: float = 2):
    with urlopen(url, timeout=timeout) as response:
        return json.load(response)


@pytest.fixture
def diagnostic_container(b1_postgres, b1_kafka, b1_jaeger) -> DockerContainer:
    """Run the application with the same locked dependencies and source as the check runner."""
    with closing(docker.from_env()) as client:
        runner = client.containers.list(
            filters={
                "label": [
                    f"com.docker.compose.project={os.environ['POC03_CHECK_PROJECT']}",
                    "com.docker.compose.service=backend-check",
                    "com.docker.compose.oneoff=True",
                ]
            }
        )[0]
        source = next(
            mount["Source"]
            for mount in runner.attrs["Mounts"]
            if mount["Destination"] == "/workspace/backend"
        )
        return (
            DockerContainer(
                runner.image.id,
                network_mode="host",
                log_config=docker.types.LogConfig(type="json-file"),
            )
            .with_volume_mapping(source, "/workspace/backend", mode="ro")
            .with_env("DJANGO_DEBUG", "true")
            .with_env("DATABASE_URL", b1_postgres)
            .with_env("KAFKA_BOOTSTRAP_SERVERS", b1_kafka.bootstrap_servers)
            .with_env("OTEL_SERVICE_NAME", "poc03-diagnostic")
            .with_env("OTEL_EXPORTER_OTLP_ENDPOINT", b1_jaeger.otlp_url)
            .with_env("OTEL_EXPORTER_OTLP_TIMEOUT", "1")
            .with_command("python -m tests.b1.poc03_job")
        )


@pytest.fixture
def promtail():
    def collector(job: DockerContainer, loki_url: str):
        config_path = Path(__file__).resolve().parents[3] / "monitoring/promtail/config.yml"
        config = yaml.safe_load(config_path.read_text())
        config["server"]["http_listen_port"] = 0
        config["clients"][0]["url"] = f"{loki_url}/loki/api/v1/push"
        # The isolated fixture mounts only the diagnostic container's JSON log,
        # so replace production Docker discovery with that explicit test path.
        scrape_config = config["scrape_configs"][0]
        scrape_config.pop("docker_sd_configs", None)
        scrape_config.pop("relabel_configs", None)
        scrape_config["static_configs"] = [
            {
                "targets": ["localhost"],
                "labels": {
                    "job": "docker",
                    "environment": "poc03",
                    "__path__": "/logs/runtime.log",
                },
            }
        ]
        runtime = job.get_wrapped_container()
        runtime.reload()
        return (
            DockerContainer(PROMTAIL_IMAGE)
            .with_volume_mapping(runtime.attrs["LogPath"], "/logs/runtime.log", mode="ro")
            .with_env("POC03_PROMTAIL_CONFIG", yaml.safe_dump(config))
            .with_env("OTEL_ENVIRONMENT", "poc03")
            .with_kwargs(
                network_mode="host",
                entrypoint=[
                    "/bin/sh",
                    "-ec",
                    'printf "%s" "$POC03_PROMTAIL_CONFIG" > /tmp/promtail.yml; '
                    "exec /usr/bin/promtail -config.file=/tmp/promtail.yml -config.expand-env=true",
                ],
            )
        )

    return collector


@pytest.fixture
def b1_loki_allow_old_samples(b1_loki):
    baseline = b1_loki.container
    config = yaml.safe_load(baseline.env["B1_LOKI_CONFIG"])
    config["limits_config"]["reject_old_samples"] = False
    config["limits_config"]["reject_old_samples_max_age"] = "720h"
    loki = (
        DockerContainer(baseline.image)
        .with_env("B1_LOKI_CONFIG", yaml.safe_dump(config))
        .with_kwargs(
            entrypoint=[
                "/bin/sh",
                "-ec",
                'printf "%s" "$B1_LOKI_CONFIG" > /tmp/loki.yml; '
                "exec /usr/bin/loki -config.file=/tmp/loki.yml "
                "-validation.reject-old-samples=false",
            ]
        )
    )
    with local_container(loki, 3100):
        url = http_url(loki, 3100)
        wait_for_http(f"{url}/ready")
        yield url


def test_promtail_production_config_allowlists_application_containers():
    config_path = Path(__file__).resolve().parents[3] / "monitoring/promtail/config.yml"
    config = yaml.safe_load(config_path.read_text())
    scrape_config = config["scrape_configs"][0]

    discovery = scrape_config["docker_sd_configs"]
    assert discovery == [{"host": "unix:///var/run/docker.sock", "refresh_interval": "5s"}]

    relabel_configs = scrape_config["relabel_configs"]
    assert {
        "source_labels": ["__meta_docker_container_label_com_docker_compose_project"],
        "regex": "${PROMTAIL_COMPOSE_PROJECT}",
        "action": "keep",
    } in relabel_configs
    service_gate = next(
        rule
        for rule in relabel_configs
        if rule.get("source_labels") == ["__meta_docker_container_label_com_docker_compose_service"]
    )
    assert service_gate["action"] == "keep"
    assert set(service_gate["regex"].split("|")) == {
        "backend",
        "jobs-publisher",
        "jobs-worker",
        "jobs-maintenance",
        "frontend",
    }
    assert {
        "postgres",
        "kafka",
        "kafka-init",
        "jaeger",
        "loki",
        "promtail",
        "prometheus",
        "grafana",
        "kafbat-ui",
        "ingress",
        "ingress-public",
    }.isdisjoint(service_gate["regex"].split("|"))
    assert "*/*-json.log" not in config_path.read_text()


def test_promtail_runtime_allowlist_forwards_only_approved_service_logs(
    b1_loki_allow_old_samples,
):
    marker_suffix = time_ns()
    check_project = os.environ["POC03_CHECK_PROJECT"]
    project = f"{check_project}-allowlist-{marker_suffix}"
    markers = {
        "approved": f"poc03-allowlist-approved-{marker_suffix}",
        "wrong_project": f"poc03-allowlist-wrong-project-{marker_suffix}",
        "postgres": f"poc03-allowlist-postgres-{marker_suffix}",
    }
    config_path = Path(__file__).resolve().parents[3] / "monitoring/promtail/config.yml"
    config = yaml.safe_load(config_path.read_text())
    config["server"]["http_listen_port"] = 0
    config["clients"][0]["url"] = f"{b1_loki_allow_old_samples}/loki/api/v1/push"
    project_rule = next(
        rule
        for rule in config["scrape_configs"][0]["relabel_configs"]
        if rule.get("source_labels") == ["__meta_docker_container_label_com_docker_compose_project"]
    )
    project_rule["regex"] = project

    with closing(docker.from_env()) as client:
        runner = client.containers.list(
            filters={
                "label": [
                    f"com.docker.compose.project={check_project}",
                    "com.docker.compose.service=backend-check",
                    "com.docker.compose.oneoff=True",
                ]
            }
        )[0]
        image = runner.image.id

    def probe(marker: str, *, probe_project: str, service: str) -> DockerContainer:
        return (
            DockerContainer(image)
            .with_kwargs(
                entrypoint=["/bin/sh", "-ec"],
                labels={
                    "com.docker.compose.project": probe_project,
                    "com.docker.compose.service": service,
                },
                log_config=docker.types.LogConfig(type="json-file"),
            )
            .with_command(f'printf "%s\\n" "{marker}"; sleep 60')
        )

    collector = (
        DockerContainer(PROMTAIL_IMAGE)
        .with_volume_mapping("/var/lib/docker/containers", "/var/lib/docker/containers", mode="ro")
        .with_volume_mapping("/var/run/docker.sock", "/var/run/docker.sock", mode="ro")
        .with_env("POC03_PROMTAIL_CONFIG", yaml.safe_dump(config))
        .with_env("PROMTAIL_COMPOSE_PROJECT", project)
        .with_kwargs(
            network_mode="host",
            entrypoint=[
                "/bin/sh",
                "-ec",
                'printf "%s" "$POC03_PROMTAIL_CONFIG" > /tmp/promtail.yml; '
                "exec /usr/bin/promtail -config.file=/tmp/promtail.yml -config.expand-env=true",
            ],
        )
    )
    approved = probe(markers["approved"], probe_project=project, service="backend")
    wrong_project = probe(
        markers["wrong_project"], probe_project=f"{project}-other", service="backend"
    )
    postgres = probe(markers["postgres"], probe_project=project, service="postgres")

    with (
        local_container(collector),
        local_container(approved),
        local_container(wrong_project),
        local_container(postgres),
    ):
        timestamped_logs = eventually(
            lambda: approved.get_wrapped_container().logs(timestamps=True), timeout=10
        )
        first_log_line = timestamped_logs.splitlines()[0]
        log_timestamp = first_log_line.decode().split(" ", 1)[0]
        log_time_ns = int(
            datetime.fromisoformat(log_timestamp.replace("Z", "+00:00")).timestamp() * 10**9
        )
        query_start = log_time_ns - 5 * 60 * 10**9
        query_end = log_time_ns + 5 * 60 * 10**9

        def query_text(selector: str) -> str:
            streams = loki_lines(
                b1_loki_allow_old_samples,
                selector,
                query_start,
                query_end,
            )
            return "\n".join(line for stream in streams for _, line in stream["values"])

        def received_docker_logs() -> str | None:
            text = query_text('{job=~".+"}')
            return text if markers["approved"] in text else None

        deadline = monotonic() + 45
        docker_logs = None
        while monotonic() < deadline:
            docker_logs = received_docker_logs()
            if docker_logs:
                break
            sleep(0.25)
        if docker_logs is None:
            pytest.fail(
                "approved marker was not forwarded; Promtail logs:\n"
                + collector.get_wrapped_container().logs().decode()
            )
        sleep(6)
        docker_logs = query_text('{job=~".+"}')
        assert markers["approved"] in docker_logs
        assert markers["wrong_project"] not in docker_logs
        assert markers["postgres"] not in docker_logs


def job_result(job: DockerContainer) -> tuple[dict, str]:
    container = job.get_wrapped_container()
    status = container.wait(timeout=35)["StatusCode"]
    output = container.logs().decode()
    assert status == 0, output
    line = next(line for line in output.splitlines() if line.startswith("POC03_RESULT "))
    return json.loads(line.removeprefix("POC03_RESULT ")), output


def trace_from_jaeger(query_url: str, trace_id: str) -> dict:
    traces = get_json(f"{query_url}/api/traces/{trace_id}")["data"]
    return traces[0] if traces else {}


def test_jaeger_badger_expires_traces_with_shortened_ttl(b1_jaeger):
    baseline = b1_jaeger.container
    assert baseline.env["BADGER_SPAN_STORE_TTL"] == "168h"
    assert baseline.env["BADGER_EPHEMERAL"] == "false"
    short_ttl = DockerContainer(baseline.image)
    for key, value in {**baseline.env, "BADGER_SPAN_STORE_TTL": "8s"}.items():
        short_ttl.with_env(key, value)
    with local_container(short_ttl, 16686, 4318):
        query_url = http_url(short_ttl, 16686)
        wait_for_http(f"{query_url}/api/services")
        provider = TracerProvider()
        provider.add_span_processor(
            SimpleSpanProcessor(
                OTLPSpanExporter(endpoint=f"{http_url(short_ttl, 4318)}/v1/traces", timeout=3)
            )
        )
        try:
            with provider.get_tracer("poc03.retention").start_as_current_span(
                "retention-probe"
            ) as span:
                trace_id = f"{span.get_span_context().trace_id:032x}"
        finally:
            provider.shutdown()
        assert eventually(lambda: trace_from_jaeger(query_url, trace_id), timeout=5)

        def expired() -> bool:
            try:
                return not trace_from_jaeger(query_url, trace_id)
            except HTTPError as exc:
                if exc.code != 404:
                    raise
                return True

        assert eventually(expired, timeout=15)
        print(f"POC03 Jaeger trace_id={trace_id} visible then expired at shortened 8s TTL")


def loki_lines(url: str, query: str, start: int, end: int) -> list[dict]:
    params = urlencode({"query": query, "start": start, "end": end})
    return get_json(f"{url}/loki/api/v1/query_range?{params}", timeout=10)["data"]["result"]


def test_rest_to_flow_trace_survives_jaeger_restart_and_matches_loki(
    diagnostic_container, b1_jaeger, b1_loki, promtail
):
    with (
        local_container(diagnostic_container) as diagnostic,
        local_container(promtail(diagnostic, b1_loki.url)),
    ):
        result, _ = job_result(diagnostic)
        trace_id = result["trace_id"]
        jaeger = eventually(lambda: trace_from_jaeger(b1_jaeger.query_url, trace_id))
        spans = {span["operationName"]: span for span in jaeger["spans"]}
        http = "POST /api/v1/system/jobs/diagnostic"
        assert {http, "kafka.consume", "worker.process", "diagnostic.flow", "db.query"} <= set(
            spans
        )
        for parent, child in (
            (http, "kafka.consume"),
            ("kafka.consume", "worker.process"),
            ("worker.process", "diagnostic.flow"),
            (http, "outbox.publish"),
        ):
            assert any(
                ref["spanID"] == spans[parent]["spanID"] and ref["traceID"] == trace_id
                for ref in spans[child]["references"]
            )
        query_parents = {
            ref["spanID"]
            for span in jaeger["spans"]
            if span["operationName"] == "db.query"
            for ref in span["references"]
        }
        assert {spans[http]["spanID"], spans["worker.process"]["spanID"]} <= query_parents

        expected_logs = {
            "diagnostic.accept": spans[http]["spanID"],
            "outbox.publish": spans["outbox.publish"]["spanID"],
            "kafka.consume": spans["kafka.consume"]["spanID"],
            "worker.process": spans["worker.process"]["spanID"],
            "diagnostic.flow": spans["diagnostic.flow"]["spanID"],
        }

        def correlated_logs():
            query = f'{{job="docker"}} | json | trace_id="{trace_id}"'
            streams = loki_lines(b1_loki.url, query, time_ns() - HOUR_NS, time_ns())
            records = {
                record["event"]: record
                for stream in streams
                for _, line in stream["values"]
                if (record := json.loads(line))
            }
            return records if expected_logs.keys() <= records.keys() else None

        records = eventually(correlated_logs)
        assert records is not None
        for event, span_id in expected_logs.items():
            assert records[event]["span_id"] == span_id
            assert records[event]["trace_id"] == trace_id
        assert "poc03-private-value" not in json.dumps(jaeger)
        assert "poc03-private-value" not in json.dumps(records)

    b1_jaeger.container.get_wrapped_container().restart(timeout=10)
    restarted_url = http_url(b1_jaeger.container, 16686)
    wait_for_http(f"{restarted_url}/api/services")
    persisted = trace_from_jaeger(restarted_url, trace_id)
    assert {span["spanID"] for span in persisted["spans"]} == {
        span["spanID"] for span in jaeger["spans"]
    }
    print(f"POC03 trace_id={trace_id} correlated_logs={expected_logs} persisted=True offset=1")


def test_exporter_unavailable_does_not_change_committed_job_or_offset(
    b1_jaeger, b1_loki, interrupt_service, diagnostic_container, promtail
):
    with (
        interrupt_service(b1_jaeger.container),
        interrupt_service(b1_loki.container),
        local_container(diagnostic_container) as diagnostic,
        local_container(promtail(diagnostic, b1_loki.url)) as collector,
    ):
        result, output = job_result(diagnostic)
        assert result["status"] == "COMPLETED"
        assert result["offset"] == 1
        assert "Failed to export spans batch due to timeout" in output

        def failed_log_export():
            logs = collector.get_wrapped_container().logs().decode()
            return "error sending batch" in logs and "context deadline exceeded" in logs

        eventually(failed_log_export)
    print(
        f"POC03 both exporters unavailable trace_id={result['trace_id']} status=COMPLETED offset=1"
    )


def push_log(url: str, label: str, age_hours: int):
    data = {
        "streams": [
            {
                "stream": {"job": label},
                "values": [
                    [
                        str(time_ns() - age_hours * HOUR_NS),
                        label,
                    ]
                ],
            }
        ]
    }
    return urlopen(
        Request(
            f"{url}/loki/api/v1/push",
            data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"},
        ),
        timeout=3,
    )


def flush_loki(url: str) -> None:
    with urlopen(Request(f"{url}/flush", method="POST"), timeout=20) as response:
        assert response.status == 204


def test_loki_accepts_logs_inside_seven_days_and_rejects_older_logs(b1_loki):
    with push_log(b1_loki.url, "inside-window", 167) as response:
        assert response.status == 204
    with pytest.raises(HTTPError) as error:
        push_log(b1_loki.url, "outside-window", 169)
    assert error.value.code == 400
    assert "too old" in error.value.read().decode()
    with urlopen(f"{b1_loki.url}/config", timeout=3) as response:
        config = yaml.safe_load(response)
    assert config["limits_config"]["retention_period"] == "1w"
    assert config["limits_config"]["max_query_lookback"] == "1w"
    assert config["compactor"]["retention_enabled"] is True
    # Flush the historical sample so a query reads from storage rather than memory.
    flush_loki(b1_loki.url)
    assert eventually(
        lambda: loki_lines(
            b1_loki.url, '{job="inside-window"}', time_ns() - 168 * HOUR_NS, time_ns()
        )
    )
    print("POC03 Loki retention=168h inside=167h queryable outside=169h HTTP 400")


def test_loki_compactor_removes_chunks_older_than_seven_days(b1_loki):
    baseline = b1_loki.container
    config = yaml.safe_load(baseline.env["B1_LOKI_CONFIG"])
    # Allow historical backfill and queries only in this isolated experiment.
    # Keep the actual 168h retention threshold and accelerate the sweeper.
    config["limits_config"].update(reject_old_samples=False, max_query_lookback="0s")
    config["compactor"].update(compaction_interval="2s", retention_delete_delay="1s")
    config["storage_config"] = {"tsdb_shipper": {"resync_interval": "2s"}}
    loki = (
        DockerContainer(baseline.image)
        .with_env("B1_LOKI_CONFIG", yaml.safe_dump(config))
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
        for label, age in (("live-probe", 167), ("expired-probe", 169)):
            with push_log(url, label, age) as response:
                assert response.status == 204
        flush_loki(url)

        def chunk_paths():
            result = loki.get_wrapped_container().exec_run(
                ["find", "/loki/chunks/fake", "-type", "f"]
            )
            assert result.exit_code == 0, result.output.decode()
            return set(result.output.decode().splitlines())

        initial = chunk_paths()
        assert len(initial) == 2
        # Reopening TSDB rolls the active index WAL into files for the shipper
        # without waiting for Loki's scheduled index rotation.
        loki.get_wrapped_container().restart(timeout=10)
        url = http_url(loki, 3100)
        wait_for_http(f"{url}/ready")
        assert eventually(lambda: len(chunk_paths()) == 1, timeout=90)
        assert chunk_paths() < initial
        start, end = time_ns() - 172 * HOUR_NS, time_ns()
        assert eventually(lambda: loki_lines(url, '{job="live-probe"}', start, end))
        assert not loki_lines(url, '{job="expired-probe"}', start, end)
        print("POC03 Loki compactor retained 167h and physically swept 169h sample (2→1 chunks)")
