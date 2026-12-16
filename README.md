# tiddl — Hi-Res Fix (unofficial fork)

An unofficial fork of [**oskvr37/tiddl**](https://github.com/oskvr37/tiddl) that fixes
**24-bit Hi-Res (`HI_RES_LOSSLESS`) downloads** on Tidal.

`tiddl` is a CLI app written in Python for downloading tracks and videos from Tidal.

> [!WARNING]
> This is a **vibe-coded** project. It was produced with heavy AI assistance and only
> lightly reviewed by a human. It works for the author's use case, but expect rough
> edges, missing tests and possible breakage when Tidal changes something.
> Use it at your own risk.

> [!IMPORTANT]
> This app is for **personal use only** and is **not affiliated with Tidal**.
> You must make sure your use complies with Tidal's terms of service and local
> copyright law. Downloaded tracks are for personal use and may not be shared or
> redistributed. The author assumes no responsibility for misuse.

---

## What this fork fixes

Tidal's TV/device login only receives 16-bit / 44.1 kHz streams, even when a track
has a 24-bit Hi-Res master. As a result, `tiddl` with a normal login silently
downloads `LOSSLESS` (16-bit) instead of `HI_RES_LOSSLESS` (24-bit).

This fork switches the login to the **official Tidal Android client PKCE flow**, which
is allowed to request true Hi-Res streams.

### Changes vs upstream

| Change | Description |
| --- | --- |
| **Android PKCE login** | `tiddl auth login` now uses the Android client (`client_id = 6BDSRdpK9hqEBTgU`, redirect `https://tidal.com/android/login/auth`, scope `r_usr w_usr`). |
| **Legacy TV login kept** | The old device-code flow is still available as `tiddl auth login --device` (max 16-bit). |
| **Auth-aware refresh** | Token refresh uses the client that matches the login method and persists a rotated `refresh_token`. |
| **401 loop guard** | Prevents an endless refresh loop when the API keeps returning `401` (e.g. region-locked tracks). |
| **Quality fallback** | If a quality is unavailable, it steps down `HI_RES_LOSSLESS → LOSSLESS → HIGH → LOW` instead of failing the whole download. Auth/region/not-found errors are **not** retried. |

Everything else is the upstream `tiddl` 3.4.4 codebase.

---

## Requirements

- **Python 3.13+**
- **[ffmpeg](https://ffmpeg.org/download.html)** in your `PATH` — used to remux
  downloaded audio into the final format.
- A Tidal account with a Hi-Res-capable subscription for 24-bit output.

---

## Installation

> [!IMPORTANT]
> Install this fork **instead of** the PyPI `tiddl`, not alongside it. Both provide
> the same `tiddl` command, so uninstall any existing copy first.

### uv (recommended)

```bash
# remove the PyPI version if it is already installed
uv tool uninstall tiddl

# install this fork directly from GitHub
uv tool install git+https://github.com/Kvasman55/Tiddl-HiRes-Fix
```

### pip

```bash
pip uninstall -y tiddl
pip install "git+https://github.com/Kvasman55/Tiddl-HiRes-Fix"
```

### pipx

```bash
pipx uninstall tiddl
pipx install "git+https://github.com/Kvasman55/Tiddl-HiRes-Fix"
```

### Updating

```bash
# uv
uv tool install --force git+https://github.com/Kvasman55/Tiddl-HiRes-Fix

# pip
pip install --force-reinstall "git+https://github.com/Kvasman55/Tiddl-HiRes-Fix"
```

> [!NOTE]
> Do **not** run `uv tool upgrade tiddl` expecting this fork to update. That upgrades
> the PyPI package and will replace the fork with the unpatched upstream version.

### From a local clone (development)

```bash
git clone https://github.com/Kvasman55/Tiddl-HiRes-Fix
cd Tiddl-HiRes-Fix

uv venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
uv pip install -e .
```

---

## Authentication

Run:

```bash
tiddl auth login
```

1. A Tidal login page opens in your browser (or copy the printed URL).
2. Log in with your Tidal account.
3. The browser redirects to `https://tidal.com/android/login/auth?code=...`.
   The page may look blank or show an error — **that is normal**.
4. Copy the **entire URL** from the address bar, paste it into the terminal and press Enter.

You should see:

```
Logged in with the Android client! 24-bit Hi-Res downloads are now enabled.
```

If you are already logged in and want to switch to the Android client:

```bash
tiddl auth login --force
```

To use the old TV device-code flow (16-bit only):

```bash
tiddl auth login --device
```

> [!TIP]
> `tiddl auth login --no-browser` prints the URL instead of opening a browser.
> Disable ad blockers if the Tidal login page refuses to load.

---

## Usage

```bash
tiddl download url <url>
```

You can download tracks, videos, albums, artists, playlists and mixes. Short forms
such as `track/103805726` or `album/103805723` also work.

Run `tiddl download` to see all options.

### Quality

| Quality | Extension | Details |
| :---: | :---: | :--- |
| `low` | `.m4a` | 96 kbps |
| `normal` | `.m4a` | 320 kbps |
| `high` | `.flac` | 16-bit, 44.1 kHz |
| `max` | `.flac` | Up to 24-bit, 192 kHz |

Set `track_quality = "max"` in your config (see below) to request Hi-Res.

A successful 24-bit download is reported in the terminal as, for example:

```
Downloaded <track>  24-bit, 96 kHz
```

### Output templates

Filenames and folders are configurable. For example:

```toml
default = "{album.artist}/{album.title}/{item.number:02} - {item.artist} - {item.title}"
```

produces:

```
Music
└── Kanye West
    └── Graduation
        ├── 01 - Kanye West - Good Morning.flac
        ├── 02 - Kanye West - Champion.flac
        ├── 03 - Kanye West - Stronger.flac
        └── ...
```

See [`docs/templating.md`](docs/templating.md) for all available fields.

---

## Configuration

App files live in `~/.tiddl` (Windows: `C:\Users\<you>\.tiddl`). You can override the
location with the `TIDDL_PATH` environment variable.

Create `config.toml` there, or copy the example:

```bash
cp docs/config.example.toml ~/.tiddl/config.toml
```

Minimal example:

```toml
[templates]
default = "{album.artist}/{album.title}/{item.number:02} - {item.artist} - {item.title}"

[download]
track_quality = "max"
download_path = "E:/Tiddl"
```

See [`docs/config.example.toml`](docs/config.example.toml) for every option.

---

## Verifying that Hi-Res actually works

From a clone of this repository, with a valid login:

```bash
python scripts/check_quality.py            # checks a known Hi-Res track
python scripts/check_quality.py 1781892    # or pass a track id / search query
```

Expected output for a Hi-Res track:

```
Stream.audioQuality: HI_RES_LOSSLESS
Stream.bitDepth: 24
Stream.sampleRate: 44100
Auth method: android
OK: 24-bit Hi-Res is available.
```

If it reports `LOSSLESS` / `16` / `device (legacy)`, run `tiddl auth login --force`
and complete the Android login.

---

## Troubleshooting

**`Already logged in`**
Run `tiddl auth login --force`.

**Login page shows an error or stays blank**
That is expected after the redirect. Just copy the full URL from the address bar.

**Login page won't load / 403**
Disable ad blockers and content blockers, or try another browser.

**Still downloading 16-bit**
Make sure the account is logged in with `auth_method: android`
(see `~/.tiddl/auth.json`) and that `track_quality = "max"` is set.

**`uv tool upgrade` broke Hi-Res again**
Upgrading reinstalls the PyPI version. Reinstall the fork with
`uv tool install --force git+https://github.com/Kvasman55/Tiddl-HiRes-Fix`.

---

## Acknowledgements

Huge thanks to [**@oskvr37**](https://github.com/oskvr37) for creating and maintaining
[tiddl](https://github.com/oskvr37/tiddl). This fork is just a small patch on top of
their work — all the heavy lifting is theirs.

Special and sincere thanks to everyone who investigated, tested and shared the Android
PKCE workaround in
[**tiddl issue #448**](https://github.com/oskvr37/tiddl/issues/448). That discussion is
the entire reason true 24-bit Hi-Res works here: the Android client details and the
`tiddl_patches.py` idea came from the community in that thread. Thank you for sharing
your findings!

## Credits

- [Tidal API wiki](https://github.com/Fokka-Engineering/TIDAL)
- [Tidal-Media-Downloader](https://github.com/yaronzz/Tidal-Media-Downloader) (inspiration)

## License

[Apache License 2.0](LICENSE), inherited from the upstream project.
