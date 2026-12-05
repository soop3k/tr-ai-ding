# Infrastructure foundation

A0 provides the `foundation-check` Compose service. It runs once and exits with the validator's status. A1 and later application services are outside the scope of A0.

## Run the checks

Run these commands from the repository root.

```bash
./scripts/check-foundation.sh
docker compose build foundation-check
docker compose run --rm -T foundation-check
```

The host runner validates the checkout and applies host-only policy checks to rendered Compose JSON. The image entrypoint runs the same standard-library validator against the snapshot at `/contract`. The unprivileged container runs offline. Docker may need registry access to fetch the base image during the build. Dependency installation and advisory audits run separately from the foundation checks. See the [dependency lock workflow](../README.md#dependency-locks).

## Security boundaries

- The Dockerfile uses the approved digest-pinned Python 3.12 Alpine base and sets the numeric user and group to `10001:10001`.
- Compose defines only `foundation-check` with a read-only root filesystem, `no-new-privileges`, all capabilities dropped, and `network_mode: none`. It publishes no ports and configures no mounts, including the Docker socket.
- The root `.dockerignore` allows only the foundation inputs. Local `.env` files, private keys, Git metadata, `codex-debug/` and unrelated files stay outside the build context. `codex-debug/` is preserved local user state and is excluded from both Git and the Docker candidate context; do not delete or rewrite it as part of foundation changes. Keep the allowed `.env.example` free of secrets.

## Troubleshooting

- If the host reports a missing file or lock mismatch, start with the path in the validator diagnostic. For lock drift, regenerate and verify the corresponding lock with Python 3.12 or Node.js 22.
- If Compose rendering fails, check `docker compose version` and run the render command below to see Compose's diagnostics.
- If a container run fails after a checkout change, rebuild `foundation-check` to refresh its snapshot. If the build or run cannot reach the Docker daemon, check `docker info`.

```bash
docker compose --env-file .env.example --profile '*' config --format json
```
