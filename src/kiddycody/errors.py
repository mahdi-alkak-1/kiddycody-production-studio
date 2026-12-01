"""Safe, actionable application errors (never include provider secrets)."""


class StudioError(Exception):
    pass


class ConfigurationError(StudioError):
    pass


class PersistenceError(StudioError):
    pass


class PolicyError(StudioError):
    pass


class WorkspaceError(StudioError):
    pass


class ProviderError(StudioError):
    def __init__(self, message: str, *, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable
