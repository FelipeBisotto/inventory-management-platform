"""Domain errors.

Services raise these exceptions instead of HTTP exceptions, so business rules stay independent
of the transport layer. `app.api.error_handlers` maps each one to an HTTP status code.
"""


class DomainError(Exception):
    """Base class for every expected business error."""

    code: str = "domain_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    code = "not_found"


class ConflictError(DomainError):
    """The request is valid but conflicts with the current state (e.g. duplicated name)."""

    code = "conflict"


class BusinessRuleError(DomainError):
    """The request breaks a business rule (e.g. outbound larger than the available stock)."""

    code = "business_rule_violation"


class InsufficientStockError(BusinessRuleError):
    code = "insufficient_stock"


class CommandNotUnderstoodError(DomainError):
    """The assistant could not turn a natural language command into an action."""

    code = "command_not_understood"
