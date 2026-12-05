FROM scratch AS snapshot
COPY .dockerignore .env.example Makefile compose.yml /contract/
COPY backend/pyproject.toml /contract/backend/
COPY backend/requirements/base.in backend/requirements/base.txt backend/requirements/build.in backend/requirements/build.txt backend/requirements/dev.in backend/requirements/dev.txt /contract/backend/requirements/
COPY frontend/package.json frontend/package-lock.json /contract/frontend/
COPY infrastructure/README.md /contract/infrastructure/
COPY infrastructure/foundation/Dockerfile /contract/infrastructure/foundation/
COPY infrastructure/foundation/scripts/check-foundation.sh /contract/infrastructure/foundation/scripts/
COPY scripts/check-foundation.sh scripts/foundation-contract.py /contract/scripts/

FROM cgr.dev/chainguard/python:latest-dev@sha256:60aaea7ad0d9aaf267599cc22b2b0bcca84daa39f3c61e451ec38d42e2148afc
LABEL org.opencontainers.image.base.name="cgr.dev/chainguard/python:latest-dev" \
      org.opencontainers.image.base.digest="sha256:60aaea7ad0d9aaf267599cc22b2b0bcca84daa39f3c61e451ec38d42e2148afc"

COPY --from=snapshot /contract/ /contract/

USER 10001:10001
ENTRYPOINT ["/bin/sh", "/contract/infrastructure/foundation/scripts/check-foundation.sh"]
