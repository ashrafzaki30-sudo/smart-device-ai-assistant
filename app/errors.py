"""Domain-specific exceptions mapped to clean HTTP and MCP errors."""


class AppError(Exception):
    """Base application error with HTTP status code."""

    def __init__(self, message: str, status_code: int = 500, code: str = "internal_error"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class ServiceNotConfiguredError(AppError):
    """Raised when an external AI or STT provider key is missing."""

    def __init__(self, message: str):
        super().__init__(message, status_code=503, code="service_not_configured")


class ValidationInputError(AppError):
    """Raised when user input or URL fails safety/format validation."""

    def __init__(self, message: str):
        super().__init__(message, status_code=400, code="invalid_input")


class UpstreamServiceError(AppError):
    """Raised when an upstream LLM, STT, or media host fails."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message, status_code=status_code, code="upstream_error")
