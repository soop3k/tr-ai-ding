from pathlib import Path

import pytest

pytestmark = pytest.mark.unit


PUBLIC_NGINX_CONFIG = (
    Path(__file__).resolve().parents[3] / "infrastructure" / "nginx" / "public.conf.template"
)


def test_source_test_endpoint_uses_bounded_mutation_rate_limit() -> None:
    config = PUBLIC_NGINX_CONFIG.read_text()

    assert (
        """location ~ ^/api/v1/sources/[^/]+/test$ {
      limit_req zone=api_mutations burst=10 nodelay;
      proxy_pass http://backend:8000;
    }"""
        in config
    )
