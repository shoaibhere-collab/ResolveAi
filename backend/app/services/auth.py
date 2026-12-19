"""Authentication service: signup, login and current-identity resolution.

Authorization data always comes from the database. A request body may name a
company only to *select* a tenant during login, never to grant access.
"""

from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models import Company, User
from app.schemas.auth import LoginRequest, SignupRequest
from app.schemas.user import UserRole
from app.services.base import commit
from app.services.company import get_company
from app.services.errors import AuthenticationError, ConflictError, NotFoundError
from app.services.user import get_user, get_user_by_email

# Used to spend a similar amount of time whether or not the account exists.
_DUMMY_PASSWORD_HASH = hash_password("dummy-password-that-is-never-valid")

_INVALID_CREDENTIALS = "Invalid company, email, or password."


def signup(session: Session, payload: SignupRequest) -> tuple[Company, User]:
    """Create a new company and its owner in one transaction.

    The role is forced to ``owner`` on the server; the request cannot choose
    it. The company is created here, not selected from an existing tenant.
    """
    slug_taken = session.scalar(
        select(Company.id).where(Company.slug == payload.company_slug)
    )
    if slug_taken is not None:
        raise ConflictError(
            f"A company with slug {payload.company_slug!r} already exists."
        )

    company = Company(name=payload.company_name, slug=payload.company_slug)
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=UserRole.OWNER,
        company=company,
    )
    session.add_all([company, user])
    commit(session)
    session.refresh(company)
    session.refresh(user)
    return company, user


def authenticate(session: Session, payload: LoginRequest) -> tuple[Company, User]:
    """Check credentials inside one company.

    Every failure returns the same error, so a caller cannot learn whether a
    company, an email, or only the password was wrong.
    """
    company = session.scalar(
        select(Company).where(Company.slug == payload.company_slug)
    )
    if company is None:
        verify_password(payload.password, _DUMMY_PASSWORD_HASH)
        raise AuthenticationError(_INVALID_CREDENTIALS)

    user = get_user_by_email(session, company.id, payload.email)
    if user is None:
        verify_password(payload.password, _DUMMY_PASSWORD_HASH)
        raise AuthenticationError(_INVALID_CREDENTIALS)

    if not verify_password(payload.password, user.hashed_password):
        raise AuthenticationError(_INVALID_CREDENTIALS)
    if not company.is_active or not user.is_active:
        raise AuthenticationError(_INVALID_CREDENTIALS)

    # Existing accounts with short passwords must set a compliant password
    # before they can use protected application features.
    if len(payload.password) < 8 and not user.must_change_password:
        user.must_change_password = True
        commit(session)
        session.refresh(user)

    return company, user


def change_password(session: Session, user: User, new_password: str) -> User:
    """Set a new password, clear the update flag and revoke old tokens."""
    user.hashed_password = hash_password(new_password)
    user.must_change_password = False
    user.token_version = (user.token_version or 0) + 1
    commit(session)
    session.refresh(user)
    return user


def revoke_tokens(session: Session, user: User) -> None:
    """Revoke every access token issued for this user so far."""
    session.execute(
        update(User)
        .where(User.id == user.id, User.company_id == user.company_id)
        .values(token_version=User.token_version + 1)
    )
    commit(session)
    session.expire(user, ["token_version"])
    session.refresh(user)


def resolve_current_user(
    session: Session,
    *,
    user_id: UUID,
    company_id: UUID,
    role: str,
    token_version: int,
) -> tuple[Company, User]:
    """Load the user and company named by a verified token.

    The user must belong to the token's company and the token's role must
    match the stored role. A mismatch means the token is stale, so it is
    rejected instead of silently granting old privileges.
    """
    try:
        user = get_user(session, company_id, user_id)
        company = get_company(session, company_id)
    except NotFoundError as exc:
        raise AuthenticationError("Access token does not match a user.") from exc

    if not company.is_active or not user.is_active:
        raise AuthenticationError("This account is not active.")
    if user.role != role:
        raise AuthenticationError("Access token is stale.")
    if user.token_version != token_version:
        raise AuthenticationError("Access token has been revoked.")
    return company, user
