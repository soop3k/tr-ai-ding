FROM python:3.12.8-slim-bookworm@sha256:8859bd6ca943079262c27e38b7119cdacede77c463139a15651dd340087a6cc9

WORKDIR /workspace
COPY tests/poc03/requirements.txt /workspace/tests/poc03/requirements.txt
RUN python -m pip install --no-cache-dir --require-hashes --requirement /workspace/tests/poc03/requirements.txt
COPY tests/poc03 /workspace/tests/poc03

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/workspace/tests/poc03
