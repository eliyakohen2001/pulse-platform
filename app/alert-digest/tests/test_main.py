import httpx
import pytest
from fastapi.testclient import TestClient

import main

DOWN_PAYLOAD = {
    "heartbeat": {"status": 0, "msg": "connect ECONNREFUSED"},
    "monitor": {"name": "Home router"},
    "msg": "ignored when heartbeat has a message",
}


class FakeNtfy:
    """Stands in for httpx.post: records what was sent, or fails on demand."""

    def __init__(self):
        self.calls = []
        self.status_code = 200
        self.error = None

    def post(self, url, **kwargs):
        self.calls.append({"url": url, **kwargs})
        if self.error:
            raise self.error
        return httpx.Response(self.status_code, request=httpx.Request("POST", url))


@pytest.fixture(autouse=True)
def ntfy(monkeypatch):
    # autouse: no test can reach a real ntfy by accident.
    fake = FakeNtfy()
    monkeypatch.setattr(main.httpx, "post", fake.post)
    monkeypatch.setattr(main, "NTFY_URL", "http://ntfy.test/")
    monkeypatch.setattr(main, "NTFY_TOPIC", "alerts")
    return fake


@pytest.fixture
def client():
    return TestClient(main.app)


def test_health(client, ntfy):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert ntfy.calls == []


def test_down_alert_is_forwarded(client, ntfy):
    response = client.post("/webhook/kuma", json=DOWN_PAYLOAD)

    assert response.status_code == 200
    [call] = ntfy.calls
    assert call["url"] == "http://ntfy.test/alerts"
    assert call["content"] == b"Home router is DOWN: connect ECONNREFUSED"
    assert call["timeout"] == main.NTFY_TIMEOUT_SECONDS


def test_kuma_test_button_payload_is_forwarded(client, ntfy):
    payload = {"heartbeat": None, "monitor": None, "msg": "My webhook Testing"}

    response = client.post("/webhook/kuma", json=payload)

    assert response.status_code == 200
    assert ntfy.calls[0]["content"] == b"My webhook Testing"


@pytest.mark.parametrize(
    ("status_code", "error"),
    [
        (200, httpx.ConnectError("connection refused")),
        (200, httpx.ReadTimeout("timed out")),
        (500, None),
    ],
    ids=["unreachable", "timeout", "server-error"],
)
def test_ntfy_failure_returns_502_and_logs_the_alert(client, ntfy, caplog, status_code, error):
    ntfy.status_code = status_code
    ntfy.error = error

    response = client.post("/webhook/kuma", json=DOWN_PAYLOAD)

    assert response.status_code == 502
    assert "Home router is DOWN: connect ECONNREFUSED" in caplog.text
