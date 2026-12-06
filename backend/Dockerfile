FROM python:3.12-alpine@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89

LABEL org.opencontainers.image.base.name="python:3.12-alpine" \
      org.opencontainers.image.base.digest="sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements/base.txt /tmp/requirements/base.txt
RUN python -m pip install --no-cache-dir --require-hashes \
        --disable-pip-version-check \
        -r /tmp/requirements/base.txt \
    && rm -rf /tmp/requirements

COPY config /app/config
COPY manage.py /app/manage.py

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app \
    && chown -R 10001:10001 /app

USER 10001:10001

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
