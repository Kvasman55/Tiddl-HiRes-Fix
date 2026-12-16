from typing import Any

from tiddl.core.auth.client import AndroidAuthClient, AuthClient
from tiddl.core.auth.models import (
    AuthDeviceResponse,
    AuthResponse,
    AuthResponseWithRefresh,
    AuthTokenResponse,
)


class AuthAPI:
    def __init__(self, client: AuthClient | None = None) -> None:
        self._client = client or AuthClient()

    def get_device_auth(self) -> AuthDeviceResponse:
        json_data = self._client.get_device_auth()
        return AuthDeviceResponse.model_validate(json_data)

    def get_auth(self, device_code: str) -> AuthResponseWithRefresh:
        json_data = self._client.get_auth(device_code)
        return AuthResponseWithRefresh.model_validate(json_data)

    def refresh_token(self, refresh_token: str) -> AuthResponse:
        json_data = self._client.refresh_token(refresh_token)
        return AuthResponse.model_validate(json_data)

    def logout_token(self, access_token: str) -> None:
        self._client.logout_token(access_token)


class AndroidAuthAPI:
    """Android app OAuth2 (authorization code + PKCE) authentication."""

    def __init__(self, client: AndroidAuthClient | None = None) -> None:
        self._client = client or AndroidAuthClient()

    def get_auth_url(self) -> tuple[str, str]:
        return self._client.get_auth_url()

    def get_auth(self, callback_url: str, verifier: str) -> AuthTokenResponse:
        json_data = self._client.get_auth(callback_url, verifier)
        return AuthTokenResponse.model_validate(json_data)

    def refresh_token(self, refresh_token: str) -> AuthTokenResponse:
        json_data = self._client.refresh_token(refresh_token)
        return AuthTokenResponse.model_validate(json_data)

    def get_session(self, access_token: str) -> dict[str, Any]:
        return self._client.get_session(access_token)

    def logout_token(self, access_token: str) -> None:
        self._client.logout_token(access_token)
