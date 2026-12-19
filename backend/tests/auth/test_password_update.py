from app.core.security import create_access_token, hash_password
from app.schemas.ticket import TicketCreate
from app.schemas.user import UserCreate
from app.services import ticket as ticket_service
from app.services import user as user_service


def _make_user(session, company, email="legacy@acme.test", password="short", role="owner"):
    user = user_service.create_user(
        session,
        company.id,
        UserCreate(
            email=email,
            full_name="Legacy User",
            hashed_password=hash_password(password),
            role=role,
        ),
    )
    session.commit()
    return user


def _login(client, email, password):
    return client.post(
        "/api/v1/auth/login",
        json={"company_slug": "acme", "email": email, "password": password},
    )


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_short_password_login_marks_account_and_blocks_apis(client, session, make_company):
    company = make_company("acme")
    _make_user(session, company)

    login = _login(client, "legacy@acme.test", "short")
    assert login.status_code == 200
    body = login.json()
    assert body["must_change_password"] is True
    assert body["user"]["must_change_password"] is True
    token = body["access_token"]

    me = client.get("/api/v1/auth/me", headers=_auth(token))
    assert me.status_code == 200
    assert me.json()["must_change_password"] is True

    blocked = client.get("/api/v1/tickets", headers=_auth(token))
    assert blocked.status_code == 403
    assert "Password update required" in blocked.json()["detail"]


def test_password_update_clears_flag_and_allows_apis(client, session, make_company):
    company = make_company("acme")
    _make_user(session, company)
    token = _login(client, "legacy@acme.test", "short").json()["access_token"]

    updated = client.post(
        "/api/v1/auth/update-password",
        headers=_auth(token),
        json={"new_password": "a-strong-new-password"},
    )
    assert updated.status_code == 200
    assert updated.json()["must_change_password"] is False
    assert updated.json()["user"]["must_change_password"] is False

    assert client.get("/api/v1/tickets", headers=_auth(token)).status_code == 401
    assert _login(client, "legacy@acme.test", "short").status_code == 401
    relogin = _login(client, "legacy@acme.test", "a-strong-new-password")
    assert relogin.status_code == 200
    new_token = relogin.json()["access_token"]
    assert client.get("/api/v1/tickets", headers=_auth(new_token)).status_code == 200


def test_password_update_rejects_short_password_and_keeps_block(client, session, make_company):
    company = make_company("acme")
    _make_user(session, company)
    token = _login(client, "legacy@acme.test", "short").json()["access_token"]

    response = client.post(
        "/api/v1/auth/update-password",
        headers=_auth(token),
        json={"new_password": "1234567"},
    )
    assert response.status_code == 422
    assert client.get("/api/v1/tickets", headers=_auth(token)).status_code == 403


def test_password_update_requires_authentication(client):
    response = client.post(
        "/api/v1/auth/update-password",
        json={"new_password": "a-strong-new-password"},
    )
    assert response.status_code == 401


def test_compliant_account_login_is_unaffected(client, session, make_company):
    company = make_company("acme")
    _make_user(session, company, email="normal@acme.test", password="long-enough")
    login = _login(client, "normal@acme.test", "long-enough")
    assert login.status_code == 200
    body = login.json()
    assert body["must_change_password"] is False
    assert body["user"]["must_change_password"] is False
    assert client.get("/api/v1/tickets", headers=_auth(body["access_token"])).status_code == 200


def test_direct_token_bypass_is_blocked(client, session, make_company):
    company = make_company("acme")
    user = _make_user(session, company)
    user.must_change_password = True
    session.commit()
    token, _ = create_access_token(
        user_id=user.id, company_id=company.id, role=user.role
    )
    response = client.get("/api/v1/users", headers=_auth(token))
    assert response.status_code == 403


def test_existing_token_is_blocked_once_flag_is_set(client, session, make_company):
    company = make_company("acme")
    user = _make_user(session, company)
    token, _ = create_access_token(
        user_id=user.id, company_id=company.id, role=user.role
    )
    # The token existed before the legacy password check ran.
    user.must_change_password = True
    session.commit()

    assert client.get("/api/v1/tickets", headers=_auth(token)).status_code == 403


def test_pre_rollout_token_is_rejected_for_compliant_account(
    client, session, make_company
):
    company = make_company("acme")
    user = _make_user(session, company, email="normal@acme.test", password="long-enough")
    legacy_token, _ = create_access_token(
        user_id=user.id,
        company_id=company.id,
        role=user.role,
        password_policy_version=None,
    )

    assert client.get("/api/v1/auth/me", headers=_auth(legacy_token)).status_code == 401
    assert client.get("/api/v1/tickets", headers=_auth(legacy_token)).status_code == 401


def test_pending_and_updated_tokens_stay_tenant_isolated(
    client, session, make_company
):
    acme = make_company("acme")
    beta = make_company("beta")
    _make_user(session, acme)
    beta_owner = _make_user(
        session, beta, email="owner@beta.test", password="long-enough"
    )
    beta_ticket = ticket_service.create_ticket(
        session,
        beta.id,
        TicketCreate(subject="Beta issue", description="Private beta request."),
    )
    token = _login(client, "legacy@acme.test", "short").json()["access_token"]

    assert (
        client.patch(
            f"/api/v1/tickets/{beta_ticket.id}",
            headers=_auth(token),
            json={"status": "closed"},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/tickets", headers=_auth(token)).status_code == 403

    assert (
        client.post(
            "/api/v1/auth/update-password",
            headers=_auth(token),
            json={"new_password": "a-strong-new-password"},
        ).status_code
        == 200
    )
    assert client.get("/api/v1/tickets", headers=_auth(token)).status_code == 401
    new_token = _login(
        client, "legacy@acme.test", "a-strong-new-password"
    ).json()["access_token"]
    assert client.get("/api/v1/tickets", headers=_auth(new_token)).json()["total"] == 0
    assert (
        client.patch(
            f"/api/v1/tickets/{beta_ticket.id}",
            headers=_auth(new_token),
            json={"status": "closed"},
        ).status_code
        == 404
    )
    assert beta_owner.company_id == beta.id


def test_alias_endpoint_validates_and_updates_consistently(client, session, make_company):
    company = make_company("acme")
    _make_user(session, company)
    token = _login(client, "legacy@acme.test", "short").json()["access_token"]

    too_long = client.post(
        "/api/v1/auth/change-password",
        headers=_auth(token),
        json={"new_password": "a" * 129},
    )
    assert too_long.status_code == 422

    updated = client.post(
        "/api/v1/auth/change-password",
        headers=_auth(token),
        json={"password": "another-strong-password"},
    )
    assert updated.status_code == 200
    assert updated.json()["user"]["role"] == "owner"
    assert client.get("/api/v1/users", headers=_auth(token)).status_code == 401
    new_token = _login(
        client, "legacy@acme.test", "another-strong-password"
    ).json()["access_token"]
    assert client.get("/api/v1/users", headers=_auth(new_token)).status_code == 200
