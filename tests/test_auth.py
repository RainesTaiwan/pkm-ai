import pytest
from fastapi.testclient import TestClient

from app import main
from app.auth import OwnerOnly

GOOD = "good-token"


def fake_verifier(token, client_id):
    # Stands in for Google: only GOOD is a valid token, and it belongs to account "owner-sub"
    return {"sub": "owner-sub", "email": "me@example.com"} if token == GOOD and client_id == "cid" else None


class Spy:
    """Records whether the paid pipeline was reached."""
    def __init__(self):
        self.called = False

    def ask(self, q):
        self.called = True
        return {"found": False, "answer": "", "sources": []}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("OAUTH_CLIENT_ID", "cid")
    monkeypatch.setenv("ALLOWED_SUBS", "owner-sub")
    spy = Spy()
    monkeypatch.setattr(main, "get_pipeline", lambda: spy)
    main.app.dependency_overrides[main.owner_only] = OwnerOnly(fake_verifier)
    yield TestClient(main.app), spy
    main.app.dependency_overrides.clear()


def ask(c, token=None):
    h = {"Authorization": f"Bearer {token}"} if token else {}
    return c.post("/ask", json={"question": "hi"}, headers=h)


def test_no_token_is_401_and_nothing_paid(client):
    c, spy = client
    assert ask(c).status_code == 401 and spy.called is False


def test_bad_token_is_401(client):
    c, spy = client
    assert ask(c, "forged").status_code == 401 and spy.called is False


def test_valid_token_wrong_account_is_403(client, monkeypatch):
    c, spy = client
    monkeypatch.setenv("ALLOWED_SUBS", "someone-else")
    assert ask(c, GOOD).status_code == 403 and spy.called is False


def test_owner_gets_through(client):
    c, spy = client
    assert ask(c, GOOD).status_code == 200 and spy.called is True


def test_not_configured_fails_closed(client, monkeypatch):
    c, spy = client
    monkeypatch.delenv("OAUTH_CLIENT_ID")
    assert ask(c, GOOD).status_code == 503 and spy.called is False


def test_health_stays_public(client):
    c, _ = client
    assert c.get("/health").status_code == 200
