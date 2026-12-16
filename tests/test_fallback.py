"""Offline test for the stream quality fallback logic."""
from tiddl.core.api.api import TidalAPI
from tiddl.core.api.exceptions import ApiError


class FakeClient:
    def __init__(self, errors):
        # errors: {quality: (status, message)}
        self.errors = errors
        self.calls = []

    def fetch(self, model, endpoint, params, expire_after):
        q = params["audioquality"]
        self.calls.append(q)
        if q in self.errors:
            status, message = self.errors[q]
            raise ApiError(status=status, subStatus="4001", userMessage=message)
        return {"audioquality": q}


api = TidalAPI(
    FakeClient(
        {
            "HI_RES_LOSSLESS": (400, "Asset is not ready"),
            "LOSSLESS": (400, "Asset is not ready"),
        }
    ),
    "1",
    "IT",
)
result = api.get_track_stream(123, "HI_RES_LOSSLESS")
assert result == {"audioquality": "HIGH"}, result
assert api.client.calls == ["HI_RES_LOSSLESS", "LOSSLESS", "HIGH"], api.client.calls
print("fallback to HIGH: OK", api.client.calls)

api = TidalAPI(
    FakeClient({"HI_RES_LOSSLESS": (400, "Asset is not ready")}), "1", "IT"
)
result = api.get_track_stream(123, "HI_RES_LOSSLESS")
assert result == {"audioquality": "LOSSLESS"}, result
print("fallback to LOSSLESS: OK", api.client.calls)

api = TidalAPI(
    FakeClient({"HI_RES_LOSSLESS": (403, "Region locked")}), "1", "IT"
)
try:
    api.get_track_stream(123, "HI_RES_LOSSLESS")
except ApiError as e:
    assert e.status == 403
else:
    raise AssertionError("403 should not fall back")

assert api.client.calls == ["HI_RES_LOSSLESS"], api.client.calls
print("no fallback on auth/region errors: OK")
