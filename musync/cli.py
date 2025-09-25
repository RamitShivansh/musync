from __future__ import annotations

import os
import json
from pathlib import Path
from typing import Optional, List
import typer
from dotenv import load_dotenv

from .providers import YouTubeMusicProvider, AppleMusicProvider, SpotifyProvider
from .providers.apple_provider import AppleAuth
from .sync import sync_playlist, sync_likes
from .io_json import export_playlists, import_playlists

load_dotenv()

app = typer.Typer(add_completion=False, help="Sync playlists between Apple Music, YouTube Music, and Spotify")


def build_provider(
	name: str,
	# yt
	yt_browser_json: Optional[str],
	yt_oauth_json: Optional[str],
	yt_oauth_credentials: Optional[str],
	# apple
	apple_team_id: Optional[str],
	apple_key_id: Optional[str],
	apple_private_key_file: Optional[str],
	apple_storefront: Optional[str],
	apple_user_token: Optional[str],
	# spotify
	spotify_client_id: Optional[str],
	spotify_client_secret: Optional[str],
	spotify_redirect_uri: Optional[str],
):
	name = name.strip().lower()
	# Resolve env fallbacks
	yt_browser_json = yt_browser_json or os.getenv("YT_BROWSER_JSON")
	yt_oauth_json = yt_oauth_json or os.getenv("YT_OAUTH_JSON")
	yt_oauth_credentials = yt_oauth_credentials or os.getenv("YT_OAUTH_CREDENTIALS")
	apple_team_id = apple_team_id or os.getenv("APPLE_TEAM_ID")
	apple_key_id = apple_key_id or os.getenv("APPLE_KEY_ID")
	apple_private_key_file = apple_private_key_file or os.getenv("APPLE_PRIVATE_KEY_FILE")
	apple_storefront = apple_storefront or os.getenv("APPLE_STOREFRONT") or "us"
	apple_user_token = apple_user_token or os.getenv("APPLE_USER_TOKEN")
	spotify_client_id = spotify_client_id or os.getenv("SPOTIFY_CLIENT_ID")
	spotify_client_secret = spotify_client_secret or os.getenv("SPOTIFY_CLIENT_SECRET")
	spotify_redirect_uri = spotify_redirect_uri or os.getenv("SPOTIFY_REDIRECT_URI") or "http://127.0.0.1:8888/callback"

	if name in {"yt", "yt-music", "youtube", "youtube-music"}:
		return YouTubeMusicProvider(browser_json=yt_browser_json, oauth_json=yt_oauth_json, oauth_credentials=yt_oauth_credentials)
	if name in {"apple", "apple-music", "music"}:
		if not (apple_team_id and apple_key_id and apple_private_key_file and apple_storefront and apple_user_token):
			raise typer.BadParameter("Apple Music requires credentials via CLI or .env")
		private_key = Path(apple_private_key_file).read_text()
		auth = AppleAuth(
			team_id=apple_team_id,
			key_id=apple_key_id,
			private_key=private_key,
			storefront=apple_storefront,
			user_token=apple_user_token,
		)
		return AppleMusicProvider(auth)
	if name in {"sp", "spotify"}:
		if not (spotify_client_id and spotify_client_secret):
			raise typer.BadParameter("Spotify requires credentials via CLI or .env")
		return SpotifyProvider(client_id=spotify_client_id, client_secret=spotify_client_secret, redirect_uri=spotify_redirect_uri)
	raise typer.BadParameter(f"Unknown provider: {name}")


@app.command()
def sync(
	# providers
	source: str = typer.Option(..., "--source", "-s", help="Source provider: yt-music | apple | spotify"),
	dest: str = typer.Option(..., "--dest", "-d", help="Destination provider: yt-music | apple | spotify"),
	# yt auth
	yt_browser_json: Optional[str] = typer.Option(None, help="Path to ytmusicapi browser.json"),
	yt_oauth_json: Optional[str] = typer.Option(None, help="Path to ytmusicapi oauth token json"),
	yt_oauth_credentials: Optional[str] = typer.Option(None, help="Path to ytmusicapi oauth client credentials json"),
	# apple auth
	apple_team_id: Optional[str] = typer.Option(None, help="Apple developer Team ID"),
	apple_key_id: Optional[str] = typer.Option(None, help="MusicKit Key ID"),
	apple_private_key_file: Optional[str] = typer.Option(None, help="Path to MusicKit .p8 private key"),
	apple_storefront: Optional[str] = typer.Option(None, help="Apple Music storefront, e.g. us"),
	apple_user_token: Optional[str] = typer.Option(None, help="Apple Music user token"),
	# spotify auth
	spotify_client_id: Optional[str] = typer.Option(None, help="Spotify Client ID"),
	spotify_client_secret: Optional[str] = typer.Option(None, help="Spotify Client Secret"),
	spotify_redirect_uri: Optional[str] = typer.Option(None, help="Spotify redirect URI"),
	# behavior
	playlist_name: Optional[str] = typer.Option(None, help="Only sync a single playlist by title; default syncs all"),
	sync_likes: bool = typer.Option(False, help="Also synchronize likes"),
	like_all: bool = typer.Option(False, help="Like all synchronized songs on the destination"),
	debug: bool = typer.Option(False, help="Enable debug output"),
	debug_dir: Optional[str] = typer.Option("debug", help="Directory to write debug files when --debug is set"),
):
	"""Synchronize playlists from source to destination."""
	src = build_provider(
		name=source,
		yt_browser_json=yt_browser_json,
		yt_oauth_json=yt_oauth_json,
		yt_oauth_credentials=yt_oauth_credentials,
		apple_team_id=apple_team_id,
		apple_key_id=apple_key_id,
		apple_private_key_file=apple_private_key_file,
		apple_storefront=apple_storefront,
		apple_user_token=apple_user_token,
		spotify_client_id=spotify_client_id,
		spotify_client_secret=spotify_client_secret,
		spotify_redirect_uri=spotify_redirect_uri,
	)
	dst = build_provider(
		name=dest,
		yt_browser_json=yt_browser_json,
		yt_oauth_json=yt_oauth_json,
		yt_oauth_credentials=yt_oauth_credentials,
		apple_team_id=apple_team_id,
		apple_key_id=apple_key_id,
		apple_private_key_file=apple_private_key_file,
		apple_storefront=apple_storefront,
		apple_user_token=apple_user_token,
		spotify_client_id=spotify_client_id,
		spotify_client_secret=spotify_client_secret,
		spotify_redirect_uri=spotify_redirect_uri,
	)
	src.authenticate()
	dst.authenticate()
	debug_path = debug_dir if debug else None
	playlists = src.list_playlists()
	if playlist_name:
		playlists = [p for p in playlists if p.title == playlist_name]
		if not playlists:
			raise typer.BadParameter(f"Playlist not found on source: {playlist_name}")
	for p in playlists:
		full = src.get_playlist(p.provider_id)
		if not full:
			continue
		sync_playlist(src, dst, full, like_all=like_all, debug_dir=debug_path)
	if sync_likes:
		sync_likes(src, dst, like_all=True)


@app.command()
def export(
	provider: str = typer.Option(..., "--provider", "-p", help="Provider: yt-music | apple | spotify"),
	# yt
	yt_browser_json: Optional[str] = typer.Option(None, help="Path to ytmusicapi browser.json"),
	yt_oauth_json: Optional[str] = typer.Option(None, help="Path to ytmusicapi oauth token json"),
	yt_oauth_credentials: Optional[str] = typer.Option(None, help="Path to ytmusicapi oauth client credentials json"),
	# apple
	apple_team_id: Optional[str] = typer.Option(None, help="Apple developer Team ID"),
	apple_key_id: Optional[str] = typer.Option(None, help="MusicKit Key ID"),
	apple_private_key_file: Optional[str] = typer.Option(None, help="Path to MusicKit .p8 private key"),
	apple_storefront: Optional[str] = typer.Option(None, help="Apple Music storefront, e.g. us"),
	apple_user_token: Optional[str] = typer.Option(None, help="Apple Music user token"),
	# spotify
	spotify_client_id: Optional[str] = typer.Option(None, help="Spotify Client ID"),
	spotify_client_secret: Optional[str] = typer.Option(None, help="Spotify Client Secret"),
	spotify_redirect_uri: Optional[str] = typer.Option(None, help="Spotify redirect URI"),
	# io
	output: str = typer.Option(..., "-o", "--output", help="Output JSON path"),
	playlist_name: Optional[str] = typer.Option(None, help="Only export a single playlist by title; default exports all"),
):
	prov = build_provider(
		name=provider,
		yt_browser_json=yt_browser_json,
		yt_oauth_json=yt_oauth_json,
		yt_oauth_credentials=yt_oauth_credentials,
		apple_team_id=apple_team_id,
		apple_key_id=apple_key_id,
		apple_private_key_file=apple_private_key_file,
		apple_storefront=apple_storefront,
		apple_user_token=apple_user_token,
		spotify_client_id=spotify_client_id,
		spotify_client_secret=spotify_client_secret,
		spotify_redirect_uri=spotify_redirect_uri,
	)
	prov.authenticate()
	playlists = prov.list_playlists()
	if playlist_name:
		playlists = [p for p in playlists if p.title == playlist_name]
		if not playlists:
			raise typer.BadParameter(f"Playlist not found: {playlist_name}")
	# expand tracks
	expanded = []
	for p in playlists:
		full = prov.get_playlist(p.provider_id)
		if full:
			expanded.append(full)
	export_playlists(output, expanded)


@app.command()
def import_(
	provider: str = typer.Option(..., "--provider", "-p", help="Destination provider: yt-music | apple | spotify"),
	# yt
	yt_browser_json: Optional[str] = typer.Option(None, help="Path to ytmusicapi browser.json"),
	yt_oauth_json: Optional[str] = typer.Option(None, help="Path to ytmusicapi oauth token json"),
	yt_oauth_credentials: Optional[str] = typer.Option(None, help="Path to ytmusicapi oauth client credentials json"),
	# apple
	apple_team_id: Optional[str] = typer.Option(None, help="Apple developer Team ID"),
	apple_key_id: Optional[str] = typer.Option(None, help="MusicKit Key ID"),
	apple_private_key_file: Optional[str] = typer.Option(None, help="Path to MusicKit .p8 private key"),
	apple_storefront: Optional[str] = typer.Option(None, help="Apple Music storefront, e.g. us"),
	apple_user_token: Optional[str] = typer.Option(None, help="Apple Music user token"),
	# spotify
	spotify_client_id: Optional[str] = typer.Option(None, help="Spotify Client ID"),
	spotify_client_secret: Optional[str] = typer.Option(None, help="Spotify Client Secret"),
	spotify_redirect_uri: Optional[str] = typer.Option(None, help="Spotify redirect URI"),
	# io
	input: str = typer.Option(..., "-i", "--input", help="Input JSON path from export"),
	like_all: bool = typer.Option(False, help="Like all synchronized songs on the destination"),
	debug: bool = typer.Option(False, help="Enable debug output"),
	debug_dir: Optional[str] = typer.Option("debug", help="Directory to write debug files when --debug is set"),
):
	dest = build_provider(
		name=provider,
		yt_browser_json=yt_browser_json,
		yt_oauth_json=yt_oauth_json,
		yt_oauth_credentials=yt_oauth_credentials,
		apple_team_id=apple_team_id,
		apple_key_id=apple_key_id,
		apple_private_key_file=apple_private_key_file,
		apple_storefront=apple_storefront,
		apple_user_token=apple_user_token,
		spotify_client_id=spotify_client_id,
		spotify_client_secret=spotify_client_secret,
		spotify_redirect_uri=spotify_redirect_uri,
	)
	dest.authenticate()
	pls = import_playlists(input)
	debug_path = debug_dir if debug else None
	for p in pls:
		sync_playlist(None, dest, p, like_all=like_all, debug_dir=debug_path)


if __name__ == "__main__":
	app()
