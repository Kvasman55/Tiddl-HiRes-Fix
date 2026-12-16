"""Offline smoke test for the new Android PKCE login flow (no real network)."""
import json

import tiddl.core.auth.client as auth_client
import tiddl.cli.commands.auth as auth_cmd


class FakeResponse:
    def __init__(self, data, status_code=200):
        self._data = data
        self.status_code = status_code
        self.text = json.dumps(data)

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


def fake_request(method, url, **kwargs):
    if url.endswith("/oauth2/token"):
        data = kwargs.get("data", {})
        assert data["client_id"] == "6BDSRdpK9hqEBTgU"
        assert data["grant_type"] == "authorization_code"
        assert data["code"] == "TEST_CODE"
        assert data["redirect_uri"] == "https://tidal.com/android/login/auth"
        assert data["code_verifier"]
        return FakeResponse(
            {
                "access_token": "access-token",
                "refresh_token": "refresh-token",
                "expires_in": 3600,
                "token_type": "Bearer",
            }
        )

    if url.endswith("/v1/sessions"):
        assert kwargs["headers"]["authorization"] == "Bearer access-token"
        return FakeResponse({"userId": 12345, "countryCode": "IT"})

    raise AssertionError(f"Unexpected request: {method} {url}")


auth_client.request = fake_request
auth_cmd.typer.prompt = lambda *a, **k: (
    "https://tidal.com/android/login/auth?code=TEST_CODE&state=x"
)

data = auth_cmd._login_android(no_browser=True)

assert data.token == "access-token"
assert data.refresh_token == "refresh-token"
assert data.user_id == "12345"
assert data.country_code == "IT"
assert data.auth_method == "android"
assert data.expires_at > 0

print("Android PKCE flow smoke test: OK")
print(data.model_dump())
