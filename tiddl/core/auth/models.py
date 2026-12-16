from typing import Optional
from pydantic import BaseModel


class AuthResponse(BaseModel):
    class User(BaseModel):
        userId: int
        email: str
        countryCode: str
        fullName: Optional[str]
        firstName: Optional[str]
        lastName: Optional[str]
        nickname: Optional[str]
        username: str
        address: Optional[str]
        city: Optional[str]
        postalcode: Optional[str]
        usState: Optional[str]
        phoneNumber: Optional[str]
        birthday: Optional[int | str]
        channelId: int
        parentId: int
        acceptedEULA: bool
        created: int | str
        updated: int | str
        facebookUid: Optional[int] = None
        appleUid: Optional[str] = None
        googleUid: Optional[str] = None
        accountLinkCreated: bool
        emailVerified: bool
        newUser: bool

    user: User
    scope: str
    clientName: str
    token_type: str
    access_token: str
    expires_in: int
    user_id: int
    refresh_token: Optional[str] = None


class AuthResponseWithRefresh(AuthResponse):
    refresh_token: str


class AuthTokenResponse(BaseModel):
    """Token response used by the Android PKCE flow.

    Unlike the device-code response it does not contain the full user object,
    so user id/country code are fetched separately from the sessions endpoint.
    """

    access_token: str
    expires_in: int
    refresh_token: Optional[str] = None
    token_type: Optional[str] = None
    scope: Optional[str] = None
    user_id: Optional[int] = None


class AuthDeviceResponse(BaseModel):
    deviceCode: str
    userCode: str
    verificationUri: str
    verificationUriComplete: str
    expiresIn: int
    interval: int
