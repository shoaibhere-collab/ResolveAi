"""Authentication and authorization dependencies.

The current user is resolved only from a verified access token. The token's
user and company IDs are then checked against the database, so a caller can
never choose a tenant with a request body, query string or header.
"""

from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import TokenValidationError, decode_access_token
from app.db.session import get_db
from app.models import Company, User
from app.schemas.user import UserRole
from app.services import auth as auth_service
from app.services.errors import AuthenticationError

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="JWT access token from POST /api/v1/auth/login.",
)


@dataclass(frozen=True)
class CurrentUser:
    """The authenticated user and the company they belong to."""

    user: User
    company: Company
    role: UserRole


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user_allow_pending(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    """Resolve the caller without the mandatory-password-update block."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()

    try:
        payload = decode_access_token(credentials.credentials, settings)
        company, user = auth_service.resolve_current_user(
            session,
            user_id=payload.user_id,
            company_id=payload.company_id,
            role=payload.role,
            token_version=payload.token_version,
        )
        role = UserRole(user.role)
    except (TokenValidationError, AuthenticationError, ValueError):
        raise _unauthorized() from None

    return CurrentUser(user=user, company=company, role=role)


def get_current_user(
    current: CurrentUser = Depends(get_current_user_allow_pending),
) -> CurrentUser:
    """Resolve the caller and block accounts that must change password."""
    if current.user.must_change_password:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Password update required.",
        )
    return current


def require_roles(*roles: UserRole):
    """Build a dependency that allows only the listed roles."""
    allowed = frozenset(roles)

    def dependency(
        current: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        if current.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to do this.",
            )
        return current

    return dependency


# Common policies, ready to attach to future feature routes.
require_owner = require_roles(UserRole.OWNER)
require_admin = require_roles(UserRole.OWNER, UserRole.ADMIN)
