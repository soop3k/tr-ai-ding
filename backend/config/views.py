from django.http import JsonResponse

from . import health


def live(request):
    return JsonResponse({"status": "ok"})


def ready(request):
    try:
        if not health.database_is_ready():
            return JsonResponse(
                {"status": "unavailable", "reason": "database_unavailable"}, status=503
            )
        if not health.migrations_are_applied():
            return JsonResponse(
                {"status": "unavailable", "reason": "migrations_pending"}, status=503
            )
    except Exception:
        return JsonResponse(
            {"status": "unavailable", "reason": "database_unavailable"}, status=503
        )
    return JsonResponse({"status": "ok"})
