from django.conf import settings
from django.urls import path

from .health import HealthView, LiveView, ReadyView
from jobs.presentation import (
    CsrfView,
    DiagnosticJobCreateView,
    MarketImportJobCreateView,
    ExecutionListView,
    JobListView,
    JobRetryView,
    JobStatusView,
    LinksView,
    OpenApiSchemaView,
    SwaggerDocsView,
)
from market_data.instrument_views import InstrumentRegisterView, InstrumentSearchView
from market_data.presentation import (
    CandleListView,
    ImportStatusView,
    SourceListView,
    SourceTestView,
)
from technical_analysis.presentation import (
    AnalysisConfigurationView,
    AnalysisRunView,
    AnalysisSnapshotView,
    TechnicalRunCreateView,
)

# CSRF failures occur in middleware before DRF can render an API response.
# Route them through the same RFC 9457 contract without changing global settings.
settings.CSRF_FAILURE_VIEW = "jobs.presentation.csrf_failure"

urlpatterns = [
    path("api/v1/system/health", HealthView.as_view()),
    path("api/v1/system/csrf", CsrfView.as_view()),
    path("api/v1/system/links", LinksView.as_view()),
    path("api/v1/sources", SourceListView.as_view()),
    path("api/v1/sources/<str:source_id>/test", SourceTestView.as_view()),
    path("api/v1/imports", MarketImportJobCreateView.as_view()),
    path("api/v1/imports/<uuid:import_id>", ImportStatusView.as_view()),
    path("api/v1/instruments", InstrumentRegisterView.as_view()),
    path("api/v1/instruments/search", InstrumentSearchView.as_view()),
    path("api/v1/instruments/<uuid:instrument_id>/candles", CandleListView.as_view()),
    path("api/v1/analysis/configuration", AnalysisConfigurationView.as_view()),
    path("api/v1/analysis/technical-runs", TechnicalRunCreateView.as_view()),
    path("api/v1/analysis/runs/<uuid:run_id>", AnalysisRunView.as_view()),
    path("api/v1/analysis/runs/<uuid:run_id>/snapshot", AnalysisSnapshotView.as_view()),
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
