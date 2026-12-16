import requests

from marketlens.ingestion.sec_client import SecClient, SecRequestError


class FakeResponse:
    def __init__(self, status, payload=None):
        self.status_code, self._payload, self.content = status, payload or {}, b"{}"

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, responses):
        self.headers, self.responses, self.calls = {}, list(responses), 0

    def get(self, url, timeout=30, stream=False):
        self.calls += 1
        return self.responses.pop(0)


def make_client(responses):
    session = FakeSession(responses)
    sleeps = []
    client = SecClient("Test test@example.com", session=session, sleep=sleeps.append)
    return client, session, sleeps


def test_retries_then_succeeds():
    client, session, sleeps = make_client([FakeResponse(429), FakeResponse(503), FakeResponse(200, {"ok": 1})])
    assert client.get_json("https://x") == {"ok": 1}
    assert session.calls == 3
    assert 1 in sleeps and 2 in sleeps  # exponential backoff happened


def test_gives_up_after_max_retries():
    client, _, _ = make_client([FakeResponse(500)] * 4)
    try:
        client.get_json("https://x")
        raise AssertionError("should have raised")
    except SecRequestError:
        pass


def test_403_is_not_retried():
    client, session, _ = make_client([FakeResponse(403)])
    try:
        client.get_json("https://x")
    except SecRequestError as exc:
        assert "User-Agent" in str(exc)
    assert session.calls == 1


def test_user_agent_header_is_sent():
    _client, session, _ = make_client([])
    assert session.headers["User-Agent"] == "Test test@example.com"
    assert isinstance(requests.Session(), requests.Session)
