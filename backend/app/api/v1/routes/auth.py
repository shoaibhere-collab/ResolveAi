"""Authentication endpoints: signup, login and current identity."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user_allow_pending
from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    MeResponse,
    PasswordUpdateRequest,
    SignupRequest,
)
from app.schemas.company import CompanyRead
from app.schemas.user import UserRead
from app.core.rate_limit import (
    check_login_allowed,
    record_login_attempt,
)
from app.services import auth as auth_service
from app.services.errors import AuthenticationError, ConflictError, DatabaseError

router = APIRouter(prefix="/auth", tags=["auth"])


def _auth_response(company, user, settings: Settings) -> AuthResponse:
    """Build a token response for an authenticated user."""
    token, expires_in = create_access_token(
        user_id=user.id,
        company_id=company.id,
        role=user.role,
        settings=settings,
        token_version=user.token_version,
    )
    return AuthResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserRead.model_validate(user),
        company=CompanyRead.model_validate(company),
        must_change_password=bool(user.must_change_password),
    )


@router.post(
    "/signup",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a company and its owner",
    responses={409: {"description": "Company slug or email already exists."}},
)
def signup(
    payload: SignupRequest,
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Create a new company with an owner and return an access token."""
    try:
        company, user = auth_service.signup(session, payload)
    except ConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    except DatabaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is temporarily unavailable.",
        ) from exc
    return _auth_response(company, user, settings)


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Log in to a company",
    responses={401: {"description": "Invalid credentials."}},
)
def login(
    request: Request,
    payload: LoginRequest,
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Check credentials and return an access token for the caller's company."""
    client_ip = request.client.host if request.client else "unknown"
    allowed, retry_after = check_login_allowed(
        session, client_ip, payload.email, company_slug=payload.company_slug
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    try:
        company, user = auth_service.authenticate(session, payload)
        record_login_attempt(
            session,
            client_ip,
            payload.email,
            True,
            company_slug=payload.company_slug,
        )
    except AuthenticationError as exc:
        record_login_attempt(
            session,
            client_ip,
            payload.email,
            False,
            company_slug=payload.company_slug,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except DatabaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is temporarily unavailable.",
        ) from exc
    return _auth_response(company, user, settings)


@router.get(
    "/me",
    response_model=MeResponse,
    summary="Current user and company",
    responses={401: {"description": "Missing or invalid access token."}},
)
def me(
    current: CurrentUser = Depends(get_current_user_allow_pending),
) -> MeResponse:
    """Return the identity that the verified token resolves to."""
    return MeResponse(
        user=UserRead.model_validate(current.user),
        company=CompanyRead.model_validate(current.company),
        role=current.role,
        must_change_password=bool(current.user.must_change_password),
    )


@router.post(
    "/update-password",
    response_model=MeResponse,
    summary="Update the current user's password",
)
@router.post(
    "/change-password",
    response_model=MeResponse,
    summary="Update the current user's password",
    include_in_schema=False,
)
def update_password(
    payload: PasswordUpdateRequest,
    current: CurrentUser = Depends(get_current_user_allow_pending),
    session: Session = Depends(get_db),
) -> MeResponse:
    """Set a new compliant password and clear the mandatory-update flag."""
    try:
        user = auth_service.change_password(
            session, current.user, payload.chosen_password
        )
    except DatabaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is temporarily unavailable.",
        ) from exc
    return MeResponse(
        user=UserRead.model_validate(user),
        company=CompanyRead.model_validate(current.company),
        role=current.role,
        must_change_password=False,
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke all access tokens for the current user",
    responses={401: {"description": "Missing or invalid access token."}},
)
def logout(
    current: CurrentUser = Depends(get_current_user_allow_pending),
    session: Session = Depends(get_db),
) -> Response:
    """Revoke every token issued for the caller, including older tokens."""
    try:
        auth_service.revoke_tokens(session, current.user)
    except DatabaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is temporarily unavailable.",
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
