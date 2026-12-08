from django.conf import settings
from django.urls import path

from .health import HealthView, LiveView, ReadyView
from jobs.presentation import (
    CsrfView,
    DiagnosticJobCreateView,
    ExecutionListView,
    JobListView,
    JobRetryView,
    JobStatusView,
    LinksView,
    OpenApiSchemaView,
    SwaggerDocsView,
)

# CSRF failures occur in middleware before DRF can render an API response.
# Route them through the same RFC 9457 contract without changing global settings.
settings.CSRF_FAILURE_VIEW = "jobs.presentation.csrf_failure"

urlpatterns = [
    path("api/v1/system/health", HealthView.as_view()),
    path("api/v1/system/csrf", CsrfView.as_view()),
    path("api/v1/system/links", LinksView.as_view()),
    path("api/schema/", OpenApiSchemaView.as_view()),
    path("api/docs/", SwaggerDocsView.as_view()),
    path("health/live", LiveView.as_view()),
    path("health/ready", ReadyView.as_view()),
    path("api/v1/system/jobs/diagnostic", DiagnosticJobCreateView.as_view()),
    path("api/v1/system/diagnostics/jobs", DiagnosticJobCreateView.as_view()),
    path("api/v1/system/jobs/<uuid:job_id>", JobStatusView.as_view()),
    path("api/v1/system/jobs", JobListView.as_view()),
    path("api/v1/system/jobs/<uuid:job_id>/executions", ExecutionListView.as_view()),
    path("api/v1/system/jobs/<uuid:job_id>/retry", JobRetryView.as_view()),
]
