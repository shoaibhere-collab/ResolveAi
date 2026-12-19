"""Domain errors raised by the service layer.

Services never raise HTTP errors. The API layer, when it exists, can translate
these exceptions into responses. Cross-tenant access reports ``NotFoundError``
so a caller cannot learn that another tenant's record exists.
"""


class ServiceError(Exception):
    """Base class for expected service failures."""


class NotFoundError(ServiceError):
    """A record does not exist, or does not belong to the given company."""

    def __init__(self, entity: str, identifier: object) -> None:
        self.entity = entity
        self.identifier = identifier
        super().__init__(f"{entity} {identifier!r} was not found")


class AuthenticationError(ServiceError):
    """Credentials or a token are not valid for the requested company."""


class ValidationError(ServiceError):
    """A value is well-formed but not allowed by a business rule."""


class ConflictError(ServiceError):
    """A record violates a uniqueness rule."""


class DatabaseError(ServiceError):
    """The database rejected or failed an operation."""


class StorageError(ServiceError):
    """An uploaded file could not be stored on disk."""
