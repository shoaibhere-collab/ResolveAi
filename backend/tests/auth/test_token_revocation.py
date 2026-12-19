def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client, company_slug: str, email: str, password: str):
    return client.post(
        "/api/v1/auth/login",
        json={
            "company_slug": company_slug,
            "email": email,
            "password": password,
        },
    )


def test_logout_revokes_current_and_older_tokens(client, signup_payload):
    signup = client.post("/api/v1/auth/signup", json=signup_payload)
    assert signup.status_code == 201
    older_token = signup.json()["access_token"]
    login = _login(
        client,
        signup_payload["company_slug"],
        signup_payload["email"],
        signup_payload["password"],
    )
    assert login.status_code == 200
    current_token = login.json()["access_token"]

    logout = client.post("/api/v1/auth/logout", headers=_auth(current_token))
    assert logout.status_code == 204

    for token in (older_token, current_token):
        assert client.get("/api/v1/auth/me", headers=_auth(token)).status_code == 401
        assert client.get("/api/v1/tickets", headers=_auth(token)).status_code == 401

    fresh = _login(
        client,
        signup_payload["company_slug"],
        signup_payload["email"],
        signup_payload["password"],
    )
    assert fresh.status_code == 200
    assert (
        client.get(
            "/api/v1/tickets", headers=_auth(fresh.json()["access_token"])
        ).status_code
        == 200
    )


def test_logout_requires_authentication(client):
    assert client.post("/api/v1/auth/logout").status_code == 401


def test_logout_does_not_revoke_another_tenant(client, signup_payload):
    acme = client.post("/api/v1/auth/signup", json=signup_payload).json()
    globex_payload = {
        **signup_payload,
        "company_name": "Globex",
        "company_slug": "globex",
        "email": "owner@globex.test",
    }
    globex = client.post("/api/v1/auth/signup", json=globex_payload).json()

    assert (
        client.post(
            "/api/v1/auth/logout", headers=_auth(acme["access_token"])
        ).status_code
        == 204
    )
    assert (
        client.get("/api/v1/auth/me", headers=_auth(acme["access_token"])).status_code
        == 401
    )
    me = client.get("/api/v1/auth/me", headers=_auth(globex["access_token"]))
    assert me.status_code == 200
    assert me.json()["company"]["slug"] == "globex"


def test_logout_preserves_roles_after_fresh_login(client, signup_payload):
    signup = client.post("/api/v1/auth/signup", json=signup_payload).json()
    client.post("/api/v1/auth/logout", headers=_auth(signup["access_token"]))
    fresh = _login(
        client,
        signup_payload["company_slug"],
        signup_payload["email"],
        signup_payload["password"],
    ).json()

    assert fresh["user"]["role"] == "owner"
    assert (
        client.get(
            "/api/v1/users", headers=_auth(fresh["access_token"])
        ).status_code
        == 200
    )
