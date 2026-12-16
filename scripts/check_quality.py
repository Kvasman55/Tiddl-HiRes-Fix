"""Check which audio quality Tidal returns for the current tiddl login.

Usage:
    python check_quality.py                 # checks Michael Jackson - Thriller
    python check_quality.py 1781892         # checks a track id
    python check_quality.py "Kind of Blue"  # searches and checks the first result

After switching to the Android login the same track should report
HI_RES_LOSSLESS with bitDepth=24 instead of LOSSLESS / 16-bit.
"""
import base64
import json
import os
import re
import sys
from pathlib import Path

import requests

APP_PATH = Path(os.environ.get("TIDDL_PATH", Path.home() / ".tiddl"))
AUTH = APP_PATH / "auth.json"
API = "https://api.tidal.com/v1"


def jwt_claims(token):
    """Read (not verify) the access-token payload for diagnostics."""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload))
    except Exception:
        return {}


def get(path, params, token):
    r = requests.get(
        f"{API}/{path}",
        params=params,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def find_track(query, token, country):
    match = re.search(r"/track/(\d+)", query)
    if match:
        return get(f"tracks/{match.group(1)}", {"countryCode": country}, token)

    if query.isdigit():
        return get(f"tracks/{query}", {"countryCode": country}, token)

    search = get(
        "search",
        {"query": query, "types": "tracks,albums", "limit": 10, "countryCode": country},
        token,
    )

    tracks = search.get("tracks", {}).get("items", [])
    for track in tracks:
        if "HIRES_LOSSLESS" in track.get("mediaMetadata", {}).get("tags", []):
            return track
    if tracks:
        return tracks[0]

    for album in search.get("albums", {}).get("items", []):
        items = get(
            f"albums/{album['id']}/items",
            {"countryCode": country, "limit": 20},
            token,
        )
        if items.get("items"):
            return items["items"][0]

    raise SystemExit(f"No track found for query: {query}")


def main():
    if not AUTH.exists():
        raise SystemExit(f"Not logged in: {AUTH} does not exist. Run `tiddl auth login`.")

    auth = json.loads(AUTH.read_text(encoding="utf-8"))
    token = auth["token"]
    country = auth.get("country_code") or "US"

    query = sys.argv[1] if len(sys.argv) > 1 else "1781892"
    track = find_track(query, token, country)

    tags = track.get("mediaMetadata", {}).get("tags", [])
    print(f"Track: {track.get('title')} ({track['id']})")
    print(f"Metadata tags: {tags}")
    print(f"Track.audioQuality: {track.get('audioQuality')}")

    stream = get(
        f"tracks/{track['id']}/playbackinfopostpaywall",
        {
            "audioquality": "HI_RES_LOSSLESS",
            "playbackmode": "STREAM",
            "assetpresentation": "FULL",
        },
        token,
    )

    print(f"Stream.audioQuality: {stream.get('audioQuality')}")
    print(f"Stream.bitDepth: {stream.get('bitDepth')}")
    print(f"Stream.sampleRate: {stream.get('sampleRate')}")
    print(f"Stream.audioMode: {stream.get('audioMode')}")
    claims = jwt_claims(token)
    print(f"Auth method: {auth.get('auth_method', 'device (legacy)')}")
    print(f"Token client id (cid): {claims.get('cid')}")

    if stream.get("audioQuality") == "HI_RES_LOSSLESS" and (stream.get("bitDepth") or 0) > 16:
        print("\nOK: 24-bit Hi-Res is available.")
    else:
        print(
            "\nWARNING: Tidal returned a downgraded stream. "
            "Run `tiddl auth login` and use the Android/PKCE login."
        )


if __name__ == "__main__":
    main()
