Feature: MVP-0A isolated runtime substrate

  Scenario: A1-BDD-01 clean Compose startup
    Given a unique Compose project and temporary environment are selected
    When the runtime is started with the documented Compose definition
    Then PostgreSQL, Kafka, backend, and ingress become healthy
    And only ingress publishes a host port

  Scenario: A1-BDD-02 migration-gated health endpoints
    Given a clean runtime with completed startup migrations
    When health probes are sent through ingress
    Then /health/live and /health/ready return HTTP 200

  Scenario: A1-BDD-03 migration failure blocks readiness
    Given the backend startup migration command is replaced by a failing fixture
    When the runtime is started
    Then backend exits unsuccessfully and ingress is not ready

  Scenario: A1-BDD-04 restart preserves named-volume state
    Given a running runtime with a database marker and broker topic
    When services restart without removing named volumes
    Then the marker and topic remain and backend readiness returns HTTP 200

  Scenario: A1-BDD-05 internal ports are isolated
    Given the rendered runtime configuration
    When host port bindings are inspected
    Then only the explicitly configured ingress port is published

  Scenario: A1-BDD-06 dependency/image contract failure
    Given a runtime dependency or image contract fixture is invalid
    When the foundation/runtime validator runs
    Then validation exits non-zero with a diagnostic
