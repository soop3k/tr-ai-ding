from django.urls import path

from .health import HealthView, LiveView, ReadyView
from analysis.presentation import (
    AIRunCreateView,
    AnalysisRunUsageView,
    ExtendedAnalysisConfigurationView,
    ExtendedAnalysisRunView,
    ExtendedAnalysisSnapshotView,
    FullRunCreateView,
    LLMBudgetView,
    LLMUsageView,
)
from jobs.monitoring import JobStatisticsView, JobStepsView, StepExecutionsView
from jobs.presentation import (
    CsrfView,
    DiagnosticJobCreateView,
    MarketImportJobCreateView,
    ExecutionListView,
    JobListView,
    JobCancelView,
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
from market_data.read_views import FundamentalsView, QuoteView
from market_data.workspace import (
    DashboardView,
    SettingsView,
    TechnicalPreviewView,
    WatchlistEntryView,
    WatchlistView,
)
from technical_analysis.presentation import (
    TechnicalRunCreateView,
)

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
    path("api/v1/instruments/<uuid:instrument_id>/quote", QuoteView.as_view()),
    path("api/v1/instruments/<uuid:instrument_id>/fundamentals", FundamentalsView.as_view()),
    path("api/v1/watchlist", WatchlistView.as_view()),
    path("api/v1/watchlist/<uuid:entry_id>", WatchlistEntryView.as_view()),
    path("api/v1/settings", SettingsView.as_view()),
    path("api/v1/dashboard", DashboardView.as_view()),
    path("api/v1/analysis/technical-preview", TechnicalPreviewView.as_view()),
    path("api/v1/analysis/configuration", ExtendedAnalysisConfigurationView.as_view()),
    path("api/v1/analysis/technical-runs", TechnicalRunCreateView.as_view()),
    path("api/v1/analysis/ai-runs", AIRunCreateView.as_view()),
    path("api/v1/analysis/runs", FullRunCreateView.as_view()),
    path("api/v1/analysis/runs/<uuid:run_id>", ExtendedAnalysisRunView.as_view()),
    path("api/v1/analysis/runs/<uuid:run_id>/snapshot", ExtendedAnalysisSnapshotView.as_view()),
    path("api/v1/analysis/runs/<uuid:run_id>/usage", AnalysisRunUsageView.as_view()),
    path("api/v1/llm/budget", LLMBudgetView.as_view()),
    path("api/v1/llm/usage/<uuid:usage_id>", LLMUsageView.as_view()),
    path("api/schema/", OpenApiSchemaView.as_view()),
    path("api/docs/", SwaggerDocsView.as_view()),
    path("health/live", LiveView.as_view()),
    path("health/ready", ReadyView.as_view()),
    path("api/v1/system/jobs/diagnostic", DiagnosticJobCreateView.as_view()),
    path("api/v1/system/diagnostics/jobs", DiagnosticJobCreateView.as_view()),
    path("api/v1/system/jobs/statistics", JobStatisticsView.as_view()),
    path("api/v1/system/jobs/<uuid:job_id>", JobStatusView.as_view()),
    path("api/v1/system/jobs/<uuid:job_id>/steps", JobStepsView.as_view()),
    path(
        "api/v1/system/jobs/<uuid:job_id>/steps/<slug:step_key>/executions",
        StepExecutionsView.as_view(),
    ),
    path("api/v1/system/jobs", JobListView.as_view()),
    path("api/v1/system/jobs/<uuid:job_id>/executions", ExecutionListView.as_view()),
    path("api/v1/system/jobs/<uuid:job_id>/retry", JobRetryView.as_view()),
    path("api/v1/system/jobs/<uuid:job_id>/cancel", JobCancelView.as_view()),
]
