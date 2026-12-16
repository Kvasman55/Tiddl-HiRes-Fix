import json
import threading
import time
from logging import getLogger
from pathlib import Path
from typing import Any, Type, TypeVar, Callable, Optional

from pydantic import BaseModel
from time import sleep

from requests.exceptions import JSONDecodeError
from requests_cache import (
    CachedSession,
    StrOrPath,
    NEVER_EXPIRE,
)

from .exceptions import ApiError

T = TypeVar("T", bound=BaseModel)

API_URL = "https://api.tidal.com/v1"
MAX_RETRIES = 5
RETRY_DELAY = 2

# Minimum time between two token refreshes. Prevents an infinite 401 ->
# refresh -> 401 loop on tracks that are not available in the user's region.
REFRESH_COOLDOWN = 60
_refresh_guard = threading.Lock()

log = getLogger(__name__)


# TODO add token expiry check
# maybe refactor to aiohttp.ClientSession
class TidalClient:
    _token: str
    debug_path: Path | None
    session: CachedSession
    on_token_expiry: Optional[Callable[[], str | None]]

    def __init__(
        self,
        token: str,
        cache_name: StrOrPath,
        omit_cache: bool = False,
        debug_path: Path | None = None,
        on_token_expiry: Optional[Callable[[], str | None]] = None,
    ) -> None:
        self.on_token_expiry = on_token_expiry
        self.debug_path = debug_path
        self.session = CachedSession(
            cache_name=cache_name, always_revalidate=omit_cache
        )
        self.session.headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }
        self._token = token

    @property
    def token(self):
        return self._token

    @token.setter
    def token(self, token: str):
        self._token = token
        self.session.headers.update(
            {
                "Authorization": f"Bearer {token}",
            }
        )

    def fetch(
        self,
        model: Type[T],
        endpoint: str,
        params: dict[str, Any] = {},
        expire_after: int = NEVER_EXPIRE,
        _attempt: int = 1,
    ) -> T:
        """
        Fetch data from the API endpoint
        and parse it into the given Pydantic model.
        """

        attempt = _attempt
        retried_auth = False

        while True:
            sent_token = self.token
            res = self.session.get(
                f"{API_URL}/{endpoint}", params=params, expire_after=expire_after
            )

            if res.status_code == 401 and self.on_token_expiry and not retried_auth:
                retried_auth = True

                with _refresh_guard:
                    last_refresh = getattr(self, "_refreshed_at", 0.0)
                    if (
                        self.token == sent_token
                        and time.monotonic() - last_refresh > REFRESH_COOLDOWN
                    ):
                        self._refreshed_at = time.monotonic()
                        token = self.on_token_expiry()

                        if token:
                            self.token = token

                if self.token != sent_token:
                    continue

            log.debug(
                f"{endpoint} {params} '{'HIT' if res.from_cache else 'MISS'}' [{res.status_code}]",
            )

            try:
                data = res.json()
            except JSONDecodeError as e:
                if attempt >= MAX_RETRIES:
                    log.error(f"JSON decode failed after {MAX_RETRIES} attempts: {e}")
                    raise ApiError(
                        status=res.status_code,
                        subStatus="0",
                        userMessage="Response body does not contain valid json.",
                    )

                log.warning(f"JSON decode error, retrying {attempt}/{MAX_RETRIES}")
                sleep(RETRY_DELAY)
                attempt += 1
                continue

            if self.debug_path:
                file = self.debug_path / f"{endpoint}.json"
                file.parent.mkdir(parents=True, exist_ok=True)

                file.write_text(
                    json.dumps(
                        {
                            "status_code": res.status_code,
                            "endpoint": endpoint,
                            "params": params,
                            "data": data,
                        },
                        indent=2,
                    )
                )

            if res.status_code != 200:
                log.error(f"{endpoint=}, {params=}, {data=}")
                body = data if isinstance(data, dict) else {}
                raise ApiError(
                    status=body.get("status", res.status_code),
                    subStatus=str(body.get("subStatus", "")),
                    userMessage=(
                        body.get("userMessage")
                        or body.get("error_description")
                        or res.reason
                    ),
                )

            return model.model_validate(data)
