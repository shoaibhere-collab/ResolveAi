from app.core.security import hash_password
from app.schemas.user import UserCreate
from app.services import user as user_service


def test_signup_password_length_boundaries(client, signup_payload):
    too_short = client.post(
        "/api/v1/auth/signup", json={**signup_payload, "password": "1234567"}
    )
    assert too_short.status_code == 422

    minimum = client.post(
        "/api/v1/auth/signup",
        json={**signup_payload, "company_slug": "min", "email": "min@acme.test", "password": "12345678"},
    )
    assert minimum.status_code == 201

    too_long = client.post(
        "/api/v1/auth/signup",
        json={**signup_payload, "company_slug": "long", "email": "long@acme.test", "password": "a" * 129},
    )
    assert too_long.status_code == 422


def test_existing_short_password_account_can_still_login(client, session, make_company):
    company = make_company("legacy")
    user_service.create_user(
        session,
        company.id,
        UserCreate(
            email="legacy@acme.test",
            full_name="Legacy User",
            hashed_password=hash_password("short"),
            role="owner",
        ),
    )
    session.commit()

    response = client.post(
        "/api/v1/auth/login",
        json={"company_slug": "legacy", "email": "legacy@acme.test", "password": "short"},
    )
    assert response.status_code == 200
