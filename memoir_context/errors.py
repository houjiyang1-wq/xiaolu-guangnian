class MemoirError(Exception):
    """Base error for the memoir context service."""


class ValidationError(MemoirError):
    """Raised when an API or storage input violates a contract."""


class NotFoundError(MemoirError):
    """Raised when a requested memory does not exist."""
