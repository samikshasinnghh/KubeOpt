class KubeOptError(Exception):
    """Base class for all expected KubeOpt errors."""

    status_code: int = 500
    code: str = "internal_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(KubeOptError):
    status_code = 404
    code = "not_found"


class ValidationFailedError(KubeOptError):
    status_code = 422
    code = "validation_failed"


class DependencyUnavailableError(KubeOptError):
    """A required external system (database, Prometheus, Kubernetes) is down."""

    status_code = 503
    code = "dependency_unavailable"
