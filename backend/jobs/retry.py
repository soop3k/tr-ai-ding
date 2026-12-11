"""Shared automatic retry classification for job attempts and analysis branches."""

from market_data.provider_port import ProviderErrorCode

MARKET_TRANSIENT_ERRORS = frozenset(
    {
        ProviderErrorCode.PROVIDER_UNAVAILABLE.value,
        ProviderErrorCode.RATE_LIMITED.value,
        "FLOW_STEP_TIMEOUT",
    }
)


def analysis_can_retry(error_code: str, retryable_model_failure: bool) -> bool:
    return error_code in MARKET_TRANSIENT_ERRORS | {"LLM_OUTPUT_INVALID"} or (
        error_code == "LLM_PROVIDER_FAILURE" and retryable_model_failure
    )
