"""Read-only market quote and basic-fundamentals API."""

from uuid import UUID

from django.conf import settings
from rest_framework.request import Request
from rest_framework.response import Response

from jobs.presentation import ContractAPIView, problem
from .provider import MarketProviderError, NotConfigured, RateLimited
from .models import Instrument, ProviderMapping
from .provider_port import ProviderError, ProviderErrorCode
from .quote_service import UnsupportedMarketRead, fundamentals_result, provider_for, quote_result


class _MarketReadView(ContractAPIView):
    authentication_classes: tuple[()] = ()
    permission_classes: tuple[()] = ()
    kind = "quote"

    def get(self, request: Request, instrument_id: UUID) -> Response:
        instrument = Instrument.objects.filter(pk=instrument_id).first()
        if instrument is None:
            return problem(
                kind="instrument-not-found",
                title="Instrument not found",
                detail="The requested instrument does not exist.",
                http_status=404,
            )
        selected = request.query_params.get("provider")
        if selected is not None:
            provider_name = selected.upper()
        elif self.kind == "fundamentals":
            provider_name = "TWELVE_DATA"
        else:
            configured = settings.MARKET_DATA_PROVIDER_CONFIGURED
            alpaca_mapped = (
                configured.get("ALPACA")
                and ProviderMapping.objects.filter(
                    instrument=instrument,
                    provider="ALPACA",
                    venue=instrument.exchange,
                    verification_status=ProviderMapping.VerificationStatus.VERIFIED,
                ).exists()
            )
            # This is capability discovery before acquisition, not an automatic
            # substitution between incompatible feeds after a failed quote.
            provider_name = (
                "TWELVE_DATA" if not alpaca_mapped and configured.get("TWELVE_DATA") else "ALPACA"
            )
        if provider_name not in {"ALPACA", "TWELVE_DATA"}:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Provider is invalid.",
                http_status=400,
            )
        try:
            if self.kind == "quote":
                quote_provider = provider_for(provider_name, "quote")
                result = quote_result(instrument, provider_name, quote_provider)
            else:
                fundamentals_provider = provider_for(provider_name, "fundamentals")
                result = fundamentals_result(instrument, provider_name, fundamentals_provider)
        except UnsupportedMarketRead:
            return problem(
                kind="unsupported-capability",
                title="Unsupported capability",
                detail="The selected provider does not have verified support for this read.",
                http_status=422,
            )
        except NotConfigured:
            return problem(
                kind="provider-not-configured",
                title="Provider not configured",
                detail="The selected market-data provider is not configured.",
                http_status=503,
            )
        except ProviderError as error:
            response = problem(
                kind=error.code.value.lower().replace("_", "-"),
                title="Market-data read failed",
                detail="The selected provider could not return this data.",
                http_status={
                    ProviderErrorCode.RATE_LIMITED: 429,
                    ProviderErrorCode.UNSUPPORTED_CAPABILITY: 422,
                    ProviderErrorCode.DATA_INCOMPATIBLE: 422,
                }.get(error.code, 503),
            )
            if (
                error.code is ProviderErrorCode.RATE_LIMITED
                and error.retry_after_seconds is not None
            ):
                response["Retry-After"] = str(error.retry_after_seconds)
            return response
        except RateLimited:
            return problem(
                kind="rate-limited",
                title="Provider rate limited",
                detail="The selected provider is temporarily rate limited.",
                http_status=429,
            )
        except MarketProviderError:
            # Never include adapter messages or credentials in API responses.
            return problem(
                kind="provider-unavailable",
                title="Provider unavailable",
                detail="The selected provider could not return this data.",
                http_status=503,
            )
        return Response(result, headers={"Cache-Control": "no-store"})


class QuoteView(_MarketReadView):
    kind = "quote"


class FundamentalsView(_MarketReadView):
    kind = "fundamentals"
