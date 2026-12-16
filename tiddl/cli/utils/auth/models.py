from typing import Literal

from pydantic import BaseModel


class AuthData(BaseModel):
    token: str | None = None
    refresh_token: str | None = None
    expires_at: int = 0
    user_id: str | None = None
    country_code: str | None = None
    # "device" = old TV client (16-bit max), "android" = PKCE Android client
    # (allows true 24-bit HI_RES_LOSSLESS streams).
    auth_method: Literal["device", "android"] = "device"
