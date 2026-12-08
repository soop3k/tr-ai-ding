from __future__ import annotations

import time
from typing import Any

from django.core.management.base import BaseCommand

from jobs.worker import JobWorker


class Command(BaseCommand):
    help = "Consume committed diagnostic command outbox rows and run the production Flow."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--poll-seconds", type=float, default=1.0)

    def handle(self, *args: Any, **options: Any) -> None:
        worker = JobWorker()
        if options["once"]:
            worker.run_once()
            return
        while True:
            if not worker.run_once():
                time.sleep(max(options["poll_seconds"], 0.1))
