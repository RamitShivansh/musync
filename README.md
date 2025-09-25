# musync (Python) - Apple Music and YouTube Music playlist sync

## Features
- Sync playlists from source to destination (no deletions)
- Create destination playlist if missing; only add missing tracks
- Optional: sync likes and/or like all synchronized tracks
- JSON export/import of playlists
- Matching by ISRC when available; otherwise fuzzy title/album + duration tolerance
- Debug mode outputs conversion stats and lists in `debug/`

## Install
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configuration via .env
- Create a `.env` file (or copy `.env.example` to `.env`) and fill credentials.
- The CLI automatically loads `.env` at startup.
- Precedence: CLI flags override environment variables; environment variables override built-in defaults.

Supported variables:
- YouTube: `YT_BROWSER_JSON`, `YT_OAUTH_JSON`
- Apple: `APPLE_TEAM_ID`, `APPLE_KEY_ID`, `APPLE_PRIVATE_KEY_FILE`, `APPLE_STOREFRONT`, `APPLE_USER_TOKEN`
- Spotify: `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REDIRECT_URI`

## Auth setup

### YouTube Music
- Preferred: generate `browser.json` as described by `ytmusicapi` docs: https://ytmusicapi.readthedocs.io/en/stable/setup/browser.html
- Then set `YT_BROWSER_JSON` in `.env` or pass `--yt-browser-json`.

### Apple Music
- Requires an Apple Developer account to generate a MusicKit key.
- Set `APPLE_TEAM_ID`, `APPLE_KEY_ID`, `APPLE_PRIVATE_KEY_FILE`, `APPLE_STOREFRONT`, and `APPLE_USER_TOKEN` in `.env`, or pass via CLI flags.

### Spotify
- Create an app at https://developer.spotify.com/ and get `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET`.
- Optionally set `SPOTIFY_REDIRECT_URI` (defaults to `http://127.0.0.1:8888/callback`).

## Usage

### Sync (env-driven)
```bash
# With .env populated, minimal flags
python -m musync.main sync --source yt-music --dest spotify
```

Explicit overrides:
```bash
python -m musync.main sync \
  --source spotify --dest apple \
  --playlist-name "My Playlist" --debug
```

### Export
```bash
python -m musync.main export --provider spotify -o ./spotify_playlists.json
```

### Import
```bash
python -m musync.main import_ --provider apple -i ./yt_playlists.json --like-all --debug
```

## Debug mode
Creates files in `debug/` when `--debug` is enabled:
- `conversion_rate.json`
- `missing_songs.json`
- `new_songs.json`
- `songs_with_no_albums.json`

## Notes
- Apple Music API can be strict; some endpoints around likes require specific entitlements and may not work for all accounts.
- YouTube Music search results can include videos without full metadata; tracks without album metadata are skipped during sync.
- Spotify APIs have rate limits; the CLI batches adds and likes accordingly.
