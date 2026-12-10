"""Address the independent request guards without a database."""

import asyncio

from clinic_api.modules.access.login_limits import pair_key
from clinic_api.request_limits import JsonBodyLimit


def test_pair_key_hides_identity_and_separates_pairs():
    first = pair_key("secret", "alice", "127.0.0.1")
    assert first == pair_key("secret", "alice", "127.0.0.1")
    assert first != pair_key("secret", "alice", "127.0.0.2")
    assert "alice" not in first and "127.0.0.1" not in first


def test_json_limit_rejects_chunked_body_before_app():
    called = False

    async def app(scope, receive, send):
        nonlocal called
        called = True

    async def run():
        events = [
            {"type": "http.request", "body": b"1234", "more_body": True},
            {"type": "http.request", "body": b"56", "more_body": False},
        ]
        sent = []

        async def receive():
            return events.pop(0)

        async def send(message):
            sent.append(message)

        await JsonBodyLimit(app, 5)(
            {
                "type": "http",
                "method": "POST",
                "headers": [(b"content-type", b"application/json")],
            },
            receive,
            send,
        )
        return sent

    sent = asyncio.run(run())
    assert sent[0]["status"] == 413
    assert not called
