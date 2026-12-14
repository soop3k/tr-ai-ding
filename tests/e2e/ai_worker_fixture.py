"""Run the real FastStream worker with only the external model transport replaced."""

import asyncio
import json
import os
from time import monotonic, sleep
from unittest.mock import patch

import django
from django.conf import settings


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()
    database = settings.DATABASES["default"]
    if (
        not os.environ.get("E2E_DISPOSABLE_STACK", "").startswith("traiding-e2e-")
        or database["HOST"] != "postgres"
        or database["NAME"] != "traiding_e2e"
        or os.environ.get("OPENAI_API_KEY") != "disposable-browser-fixture"
    ):
        raise RuntimeError("The AI worker fixture is only for the disposable E2E stack")

    from jobs.models import Job
    from llm.models import Usage
    from llm.router import ModelResponse
    from messaging.worker_app import app

    def fake_completion(route, messages, credential, temperature, max_output_tokens):
        del temperature, max_output_tokens
        if (
            route.model not in {"browser-fixture", "browser-cancel"}
            or credential != "disposable-browser-fixture"
        ):
            raise RuntimeError("Unexpected route on browser fixture")
        if route.model == "browser-cancel":
            # The reservation precedes dispatch. Hold this fixture response until
            # the browser has cancelled its job, even on a slow test host.
            job_id = Usage.objects.get(model=route.model, status=Usage.State.RESERVED).job_id
            deadline = monotonic() + 25
            while not Job.objects.filter(pk=job_id, status=Job.Status.CANCELLED).exists():
                if monotonic() >= deadline:
                    raise RuntimeError("The browser did not cancel its in-flight job")
                sleep(0.1)
        prompt = "\n".join(message["content"] for message in messages)
        marker = "Untrusted evidence JSON:\n"
        if marker not in prompt:
            raise RuntimeError("No frozen evidence passed to browser fixture")
        evidence, _ = json.JSONDecoder().raw_decode(prompt.rsplit(marker, 1)[-1].lstrip())
        role = next(
            (
                name
                for name in ("technical", "fundamental", "synthesis")
                if f"supplied schema and role {name}." in prompt
            ),
            None,
        )
        if role is None:
            raise RuntimeError("No role passed to browser fixture")
        refs = [
            indicator["ref"]
            for indicator in evidence.get("indicators", [])
            if indicator["status"] == "available"
        ]
        if role == "fundamental":
            refs = [
                fact["ref"]
                for fact in evidence.get("facts", [])
                if fact["availability"] == "AVAILABLE"
            ]
        payload = {
            "schema_version": "1",
            "role": role,
            "summary": {
                "technical": "Zapisany wskaźnik jest dostępny.",
                "fundamental": "Raport zachowuje ograniczenia danych fundamentalnych.",
                "synthesis": "Synteza zapisanych obserwacji.",
            }[role],
            "trend": "UNKNOWN",
            "observations": [{"text": "Dostępny zapis dowodu.", "evidence_refs": refs[:1]}]
            if refs
            else [],
        }
        return ModelResponse(
            text=json.dumps(payload),
            model=route.model,
            prompt_tokens=42,
            completion_tokens=12,
        )

    with patch("llm.litellm_transport.call_model", new=fake_completion):
        asyncio.run(app.run())


if __name__ == "__main__":
    main()
