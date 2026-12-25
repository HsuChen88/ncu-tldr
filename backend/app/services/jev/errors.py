"""Stable error codes raised by Jev. Messages never carry review text."""


class JevError(Exception):
    code: str = "jev_error"

    def __init__(self, code: str | None = None) -> None:
        if code is not None:
            self.code = code
        super().__init__(self.code)


class JevTransientError(JevError):
    """Retryable: jev_timeout, jev_network_error, jev_rate_limited, jev_provider_5xx."""

    code = "jev_provider_5xx"


class JevPermanentError(JevError):
    """Not retryable: jev_invalid_input, jev_content_policy, jev_auth_failed, jev_invalid_response."""

    code = "jev_invalid_response"
