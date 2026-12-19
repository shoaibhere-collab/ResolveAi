"""HTTP tests for signup, login, current user and role checks."""

import time
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.api.deps import CurrentUser, require_roles
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.models import Company, User
from app.schemas.user import UserCreate, UserRole
from app.services import user as user_service

SIGNUP_URL = "/api/v1/auth/signup"
LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/auth/me"

OTHER_SIGNUP = {
    "company_name": "Globex",
    "company_slug": "globex",
    "email": "owner@globex.test",
    "full_name": "Globex Owner",
    "password": "another strong password",
}


def _signup(client, payload):
    response = client.post(SIGNUP_URL, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _me(client, token):
    return client.get(ME_URL, headers={"Authorization": f"Bearer {token}"})


def _forged_token(**overrides) -> str:
    settings = get_settings()
    now = int(time.time())
    claims = {
        "sub": str(uuid4()),
        "company_id": str(uuid4()),
        "role": "owner",
        "type": "access",
        "iss": settings.jwt_issuer,
        "iat": now,
        "exp": now + 300,
        "jti": uuid4().hex,
    }
    claims.update(overrides)
    return jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def test_signup_returns_owner_token_without_secrets(client, signup_payload) -> None:
    body = _signup(client, signup_payload)

    assert body["token_type"] == "bearer"
    assert body["expires_in"] == get_settings().jwt_access_token_expire_minutes * 60
    assert body["user"]["email"] == "owner@acme.test"
    assert body["user"]["role"] == "owner"
    assert body["company"]["slug"] == "acme"
    assert "hashed_password" not in body["user"]
    assert "password" not in body["user"]
    assert "password" not in body

    me = _me(client, body["access_token"])
    assert me.status_code == 200
    assert me.json()["user"]["id"] == body["user"]["id"]
    assert me.json()["company"]["id"] == body["company"]["id"]
    assert me.json()["role"] == "owner"


def test_signup_rejects_duplicate_slug(client, signup_payload) -> None:
    _signup(client, signup_payload)

    response = client.post(
        SIGNUP_URL, json={**signup_payload, "email": "other@acme.test"}
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "extra",
    [{"company_id": str(uuid4())}, {"user_id": str(uuid4())}, {"role": "owner"}],
)
def test_signup_rejects_client_supplied_identity(
    client, signup_payload, extra
) -> None:
    response = client.post(SIGNUP_URL, json={**signup_payload, **extra})

    assert response.status_code == 422


@pytest.mark.parametrize(
    "changes",
    [
        {"password": "short"},
        {"email": "not-an-email"},
        {"company_slug": "Not A Slug"},
        {"company_name": "   "},
    ],
)
def test_signup_validates_input(client, signup_payload, changes) -> None:
    response = client.post(SIGNUP_URL, json={**signup_payload, **changes})

    assert response.status_code == 422


def test_login_returns_token(client, signup_payload) -> None:
    _signup(client, signup_payload)

    response = client.post(
        LOGIN_URL,
        json={
            "company_slug": "acme",
            "email": "OWNER@ACME.TEST",
            "password": signup_payload["password"],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["role"] == "owner"
    assert _me(client, body["access_token"]).status_code == 200


def _login(client, **changes):
    payload = {
        "company_slug": "acme",
        "email": "owner@acme.test",
        "password": "correct horse battery",
        **changes,
    }
    return client.post(LOGIN_URL, json=payload)


def test_login_rejects_wrong_password(client, signup_payload) -> None:
    _signup(client, signup_payload)

    response = _login(client, password="wrong password")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_login_validation_does_not_echo_password(client, signup_payload) -> None:
    _signup(client, signup_payload)
    password = "x" * 129

    response = _login(client, password=password)

    assert response.status_code == 422
    assert password not in response.text
    assert all("input" not in item for item in response.json()["detail"])


def test_login_rejects_unknown_email(client, signup_payload) -> None:
    _signup(client, signup_payload)

    assert _login(client, email="missing@acme.test").status_code == 401


def test_login_rejects_wrong_company(client, signup_payload) -> None:
    _signup(client, signup_payload)

    assert _login(client, company_slug="globex").status_code == 401


def test_login_rejects_inactive_user(client, signup_payload, session) -> None:
    _signup(client, signup_payload)
    user = session.scalar(select(User).where(User.email == "owner@acme.test"))
    user_service.update_user(
        session,
        user.company_id,
        user.id,
        user_service.UserUpdate(is_active=False),
    )

    assert _login(client).status_code == 401


def test_me_requires_a_token(client) -> None:
    assert client.get(ME_URL).status_code == 401


@pytest.mark.parametrize(
    "token",
    [
        "not-a-token",
        _forged_token(exp=int(time.time()) - 1),
        _forged_token(),
        _forged_token(role="admin"),
    ],
)
def test_me_rejects_invalid_tokens(client, token) -> None:
    assert _me(client, token).status_code == 401


def test_me_rejects_token_signed_with_other_secret(client, signup_payload) -> None:
    body = _signup(client, signup_payload)
    claims = jwt.decode(
        body["access_token"], get_settings().jwt_secret, algorithms=["HS256"]
    )
    forged = jwt.encode(
        claims, "attacker-secret-that-is-long-enough", algorithm="HS256"
    )

    assert _me(client, forged).status_code == 401


def test_me_rejects_tampered_company(client, signup_payload) -> None:
    body = _signup(client, signup_payload)
    other = _signup(client, OTHER_SIGNUP)
    claims = jwt.decode(
        body["access_token"], get_settings().jwt_secret, algorithms=["HS256"]
    )
    claims["company_id"] = other["company"]["id"]
    mismatched = jwt.encode(
        claims, get_settings().jwt_secret, algorithm=get_settings().jwt_algorithm
    )

    assert _me(client, mismatched).status_code == 401


def test_tenants_get_only_their_own_company(client, signup_payload) -> None:
    acme = _signup(client, signup_payload)
    globex = _signup(client, OTHER_SIGNUP)

    acme_me = _me(client, acme["access_token"]).json()
    globex_me = _me(client, globex["access_token"]).json()

    assert acme_me["company"]["slug"] == "acme"
    assert globex_me["company"]["slug"] == "globex"
    assert acme_me["company"]["id"] != globex_me["company"]["id"]

    assert _login(client, company_slug="globex").status_code == 401


def test_role_dependency_allows_and_denies(session, signup_payload) -> None:
    from app.services import auth as auth_service
    from app.schemas.auth import SignupRequest

    company, user = auth_service.signup(
        session, SignupRequest(**signup_payload)
    )
    current = CurrentUser(user=user, company=company, role=UserRole.OWNER)

    assert require_roles(UserRole.OWNER)(current) is current
    assert require_roles(UserRole.OWNER, UserRole.ADMIN)(current) is current

    with pytest.raises(HTTPException) as exc:
        require_roles(UserRole.AGENT, UserRole.VIEWER)(current)
    assert exc.value.status_code == 403


def test_me_reports_agent_role(client, session, signup_payload) -> None:
    _signup(client, signup_payload)
    company = session.scalar(select(Company).where(Company.slug == "acme"))
    agent = user_service.create_user(
        session,
        company.id,
        UserCreate(
            email="agent@acme.test",
            full_name="Agent Smith",
            hashed_password=hash_password("agent password"),
            role=UserRole.AGENT,
        ),
    )
    token, _ = create_access_token(
        user_id=agent.id, company_id=company.id, role=UserRole.AGENT
    )

    response = _me(client, token)

    assert response.status_code == 200
    assert response.json()["role"] == "agent"
    assert response.json()["user"]["email"] == "agent@acme.test"


def test_deleted_user_token_is_rejected(
    client, session, signup_payload
) -> None:
    body = _signup(client, signup_payload)
    user = session.scalar(select(User).where(User.email == "owner@acme.test"))
    user_service.delete_user(session, user.company_id, user.id)

    assert _me(client, body["access_token"]).status_code == 401
