import base64
import hashlib
import logging
import os
import re
import urllib.parse
from os import environ
from requests import request
from typing import Any, TypeAlias

from tiddl.core.auth.exceptions import AuthClientError

log = logging.getLogger("tiddl")


def get_auth_credentials() -> tuple[str, str]:
    ENV_KEY = "TIDDL_AUTH"

    client_id, client_secret = (
        base64.b64decode(
            "NE4zbjZRMXg5NUxMNUs3cDtvS09YZkpXMzcxY1g2eGFaMFB5aGdHTkJkTkxsQlpkNEFLS1lvdWdNamlrPQ=="
        )
        .decode()
        .split(";")
    )

    env_value = environ.get(ENV_KEY, None)

    if env_value:
        client_id, client_secret = env_value.split(";")

    log.debug(f"{client_id=}, {bool(env_value)=}")

    return client_id, client_secret


AUTH_URL = "https://auth.tidal.com/v1/oauth2"
CLIENT_ID, CLIENT_SECRET = get_auth_credentials()

# Official Tidal Android client. Tokens issued for this client are allowed to
# request true HI_RES_LOSSLESS (24-bit) streams, unlike the TV client used by
# the device-code flow.
ANDROID_CLIENT_ID = "6BDSRdpK9hqEBTgU"
ANDROID_REDIRECT_URI = "https://tidal.com/android/login/auth"
LOGIN_URL = "https://login.tidal.com/authorize"

JSON: TypeAlias = dict[str, Any]


def _auth_error(res) -> AuthClientError:
    """Build AuthClientError from a Tidal OAuth error response."""
    try:
        data = res.json()
    except ValueError:
        data = {}

    if not isinstance(data, dict):
        data = {}

    return AuthClientError(
        status=data.get("status", res.status_code),
        error=data.get("error"),
        sub_status=str(data.get("sub_status") or data.get("subStatus") or ""),
        error_description=data.get("error_description") or res.text[:300],
    )


def extract_authorization_code(value: str) -> str:
    """Accept either the full redirect URL or a bare authorization code."""
    value = value.strip()

    match = re.search(r"[?&#]code=([^&#\s]+)", value)
    if match:
        return urllib.parse.unquote(match.group(1))

    # A bare code is also accepted (handy when the browser only shows the code).
    if value and "://" not in value and " " not in value:
        return value

    raise ValueError(
        "No authorization code found. Paste the full URL from the address bar "
        "(it should contain '?code=...')."
    )


class AuthClient:

    def __init__(self) -> None:
        self.auth_url = AUTH_URL
        self.client_id = CLIENT_ID
        self.client_secret = CLIENT_SECRET

    def get_device_auth(self) -> JSON:
        res = request(
            "POST",
            f"{self.auth_url}/device_authorization",
            data={"client_id": self.client_id, "scope": "r_usr+w_usr+w_sub"},
        )

        res.raise_for_status()

        return res.json()

    def get_auth(self, device_code: str) -> JSON:
        res = request(
            "POST",
            f"{self.auth_url}/token",
            data={
                "client_id": self.client_id,
                "device_code": device_code,
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "scope": "r_usr+w_usr+w_sub",
            },
            auth=(self.client_id, self.client_secret),
        )

        json_data = res.json()

        if res.status_code != 200:
            raise AuthClientError(**json_data)

        return json_data

    def refresh_token(self, refresh_token: str) -> JSON:
        res = request(
            "POST",
            f"{self.auth_url}/token",
            data={
                "client_id": self.client_id,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
                "scope": "r_usr+w_usr+w_sub",
            },
            auth=(self.client_id, self.client_secret),
        )

        res.raise_for_status()

        return res.json()

    def logout_token(self, access_token: str) -> None:
        res = request(
            "POST",
            "https://api.tidal.com/v1/logout",
            headers={"authorization": f"Bearer {access_token}"},
        )

        res.raise_for_status()


class AndroidAuthClient:
    """OAuth2 authorization-code + PKCE client for the Tidal Android app."""

    def __init__(self) -> None:
        self.auth_url = AUTH_URL
        self.client_id = ANDROID_CLIENT_ID
        self.redirect_uri = ANDROID_REDIRECT_URI

    def get_auth_url(self) -> tuple[str, str]:
        """Return (authorization URL, PKCE code verifier)."""
        verifier = (
            base64.urlsafe_b64encode(os.urandom(32)).decode("utf-8").rstrip("=")
        )
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("utf-8")).digest())
            .decode("utf-8")
            .rstrip("=")
        )

        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "appMode": "android",
            "lang": "en",
            "restrictSignup": "true",
            "autoredirect": "true",
            "scope": "r_usr w_usr",
        }

        return f"{LOGIN_URL}?{urllib.parse.urlencode(params)}", verifier

    def get_auth(self, callback_url: str, verifier: str) -> JSON:
        code = extract_authorization_code(callback_url)

        res = request(
            "POST",
            f"{self.auth_url}/token",
            data={
                "client_id": self.client_id,
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self.redirect_uri,
                "code_verifier": verifier,
            },
            timeout=30,
        )

        if res.status_code != 200:
            raise _auth_error(res)

        return res.json()

    def refresh_token(self, refresh_token: str) -> JSON:
        res = request(
            "POST",
            f"{self.auth_url}/token",
            data={
                "client_id": self.client_id,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=30,
        )

        if res.status_code != 200:
            raise _auth_error(res)

        return res.json()

    def get_session(self, access_token: str) -> JSON:
        res = request(
            "GET",
            "https://api.tidal.com/v1/sessions",
            headers={"authorization": f"Bearer {access_token}"},
            timeout=30,
        )

        if res.status_code != 200:
            raise _auth_error(res)

        return res.json()

    def logout_token(self, access_token: str) -> None:
        res = request(
            "POST",
            "https://api.tidal.com/v1/logout",
            headers={"authorization": f"Bearer {access_token}"},
        )

        res.raise_for_status()
