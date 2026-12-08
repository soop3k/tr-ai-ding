from argparse import ArgumentParser
from time import sleep
from typing import Any

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from jobs.maintenance import cleanup_terminal_jobs, reap_expired_leases


class Command(BaseCommand):
    help = "Interrupt jobs with expired leases so they can be retried manually."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "--watch", action="store_true", help="Repeat the sweep every 5 seconds."
        )

    def handle(self, *args: Any, **options: Any) -> None:
        while True:
            interrupted = reap_expired_leases()
            deleted = cleanup_terminal_jobs()
            if interrupted or deleted or not options["watch"]:
                self.stdout.write(
                    f"Interrupted {interrupted} expired job lease(s); "
                    f"deleted {deleted} terminal job(s)."
                )
            if not options["watch"]:
                return
            sleep(5)
            close_old_connections()
