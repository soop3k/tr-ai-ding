FROM scratch AS snapshot
COPY .dockerignore .env.example Makefile compose.yml /contract/
COPY backend/pyproject.toml /contract/backend/
COPY backend/requirements/base.in backend/requirements/base.txt backend/requirements/build.in backend/requirements/build.txt backend/requirements/dev.in backend/requirements/dev.txt /contract/backend/requirements/
COPY frontend/package.json frontend/package-lock.json /contract/frontend/
COPY infrastructure/README.md /contract/infrastructure/
COPY infrastructure/foundation/Dockerfile /contract/infrastructure/foundation/
COPY infrastructure/foundation/scripts/check-foundation.sh /contract/infrastructure/foundation/scripts/
COPY scripts/check-foundation.sh scripts/foundation-contract.py /contract/scripts/

FROM python:3.12-alpine@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89
LABEL org.opencontainers.image.base.name="python:3.12-alpine" \
      org.opencontainers.image.base.digest="sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89"

COPY --from=snapshot /contract/ /contract/

USER 10001:10001
ENTRYPOINT ["/bin/sh", "/contract/infrastructure/foundation/scripts/check-foundation.sh"]
