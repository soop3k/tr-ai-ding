# Runtime BDD checks

Run the isolated runtime suite from the repository root:

```bash
bash tests/runtime/test_runtime.sh
```

The runner uses a unique Compose project, temporary environment file, named
volumes, and an ephemeral ingress port. It removes only volumes labeled with
those unique project names during cleanup; the persistence scenario itself
restarts without `down -v`, and the runner never mounts the Docker socket into
a runtime service. A missing Docker daemon is reported as `BLOCKED` because
static configuration cannot prove the runtime scenarios.
