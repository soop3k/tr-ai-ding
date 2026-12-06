FROM python@sha256:4a68d3169325c47e1bafbb86425220f03fbdff6f079a419e8d39407183288217

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
WORKDIR /work
COPY backend/requirements/base.txt backend/requirements/dev.txt /tmp/backend/
COPY tests/poc02/requirements.txt /tmp/poc02.txt
RUN python -m pip --isolated install --disable-pip-version-check --no-cache-dir \
    --index-url https://pypi.org/simple --only-binary=:all: --require-hashes \
    -r /tmp/backend/dev.txt -r /tmp/poc02.txt \
    && python -m pip check
COPY tests/poc02/*.py ./tests/poc02/
COPY backend/pyproject.toml backend/pyproject.toml
USER 10001:10001
