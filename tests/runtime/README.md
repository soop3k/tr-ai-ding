# Runtime BDD checks

Run the isolated runtime suite from the repository root:

```bash
bash tests/runtime/test_runtime.sh
```

The same executable suite is available through the documented Make target:

```bash
make test-bdd
```

The runner uses a unique Compose project, temporary environment file, named
volumes, and an ephemeral ingress port. It removes only volumes labeled with
those unique project names during cleanup; the persistence scenario itself
restarts without `down -v`. After restart, every service must have a new
container start timestamp and a fresh healthy state, so stale pre-restart
`healthy`/`running` state is not accepted. On
failure, the runner prints Compose status plus per-service inspect state and
the last 80 log lines. The runner never mounts the Docker socket into a runtime
service. A missing Docker daemon is reported as `BLOCKED` because static
configuration cannot prove the runtime scenarios.
