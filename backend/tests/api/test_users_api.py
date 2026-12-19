"""HTTP tests for the company member list used by the Inbox."""

import pytest

from app.core.security import create_access_token

USERS_URL = "/api/v1/users"


def _headers(user) -> dict[str, str]:
    token, _ = create_access_token(
        user_id=user.id, company_id=user.company_id, role=user.role
    )
    return {"Authorization": f"Bearer {token}"}


def test_list_requires_authentication(client) -> None:
    assert client.get(USERS_URL).status_code == 401


def test_list_is_company_scoped(client, make_company, make_user) -> None:
    acme = make_company("acme")
    owner = make_user(acme, email="owner@acme.test", role="owner")
    agent = make_user(acme, email="agent@acme.test", role="agent")
    globex = make_company("globex")
    stranger = make_user(globex, email="owner@globex.test", role="owner")

    response = client.get(USERS_URL, headers=_headers(owner))

    assert response.status_code == 200
    body = response.json()
    ids = {item["id"] for item in body["items"]}
    assert ids == {str(owner.id), str(agent.id)}
    assert str(stranger.id) not in ids
    assert body["total"] == 2
    assert all("hashed_password" not in item for item in body["items"])


def test_list_paginates(client, make_company, make_user) -> None:
    acme = make_company("acme")
    owner = make_user(acme, email="owner@acme.test", role="owner")
    make_user(acme, email="agent@acme.test", role="agent")

    response = client.get(
        USERS_URL, params={"limit": 1, "offset": 0}, headers=_headers(owner)
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert len(response.json()["items"]) == 1


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 501}, {"offset": -1}])
def test_list_rejects_invalid_pagination(client, make_company, make_user, params):
    acme = make_company("acme")
    owner = make_user(acme)

    response = client.get(USERS_URL, params=params, headers=_headers(owner))

    assert response.status_code == 422
