"""Offline test for the 401 refresh loop guard."""
from tiddl.core.api.client import TidalClient
from tiddl.core.api.exceptions import ApiError


class FakeResponse:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self._data = data
        self.from_cache = False
        self.reason = "Unauthorized"

    def json(self):
        return self._data


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.headers = {}
        self.calls = 0

    def get(self, *args, **kwargs):
        self.calls += 1
        return self.responses.pop(0)


client = TidalClient("old-token", "unused-cache")
client.session = FakeSession(
    [
        FakeResponse(401, {"status": 401, "subStatus": 1, "userMessage": "expired"}),
        FakeResponse(200, {"ok": True}),
    ]
)

refreshes = []


def refresh():
    refreshes.append(1)
    return "new-token"


client.on_token_expiry = refresh

# model must be a pydantic model; use a tiny one
from pydantic import BaseModel


class M(BaseModel):
    ok: bool


result = client.fetch(M, "test")
assert result.ok is True
assert client.session.calls == 2
assert refreshes == [1]
assert client.token == "new-token"
print("401 refresh then retry: OK")

# Now simulate a permanently 401 track: token refresh returns the same token,
# so it must not loop forever.
client = TidalClient("same-token", "unused-cache")
client.session = FakeSession(
    [
        FakeResponse(401, {"status": 401, "subStatus": 1, "userMessage": "region"}),
    ]
)
client.on_token_expiry = lambda: "same-token"

try:
    client.fetch(M, "test")
except ApiError as e:
    assert e.status == 401
    print("401 without token change raises (no loop): OK")
else:
    raise AssertionError("Expected ApiError")
