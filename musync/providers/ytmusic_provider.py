from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional
from ytmusicapi import OAuthCredentials, YTMusic
from ..models import Playlist, Track
from ..matching import is_potential_match, similarity


class YouTubeMusicProvider:
	def __init__(self, *, browser_json: Optional[str] = None, oauth_json: Optional[str] = None, oauth_credentials: Optional[str] = None, client_id: Optional[str] = None, client_secret: Optional[str] = None) -> None:
		self.browser_json = browser_json
		self.oauth_json = oauth_json
		self.oauth_credentials = oauth_credentials
        self.client_id = client_id
        self.client_secret = client_secret
		self.yt: Optional[YTMusic] = None

	def name(self) -> str:
		return "yt-music"

	def authenticate(self) -> None:
		# Prefer browser auth if provided
		if self.browser_json:
			self.yt = YTMusic(self.browser_json)
			return
		# OAuth via client credentials + token file
		if self.oauth_json:
			self.yt = YTMusic(self.oauth_json, oauth_credentials=OAuthCredentials(self.client_id, self.client_secret))
			return
		raise RuntimeError("YouTube Music requires --yt-browser-json or --yt-oauth-json with --yt-oauth-credentials (or set in .env)")

	def list_playlists(self) -> List[Playlist]:
		assert self.yt is not None
		playlists = self.yt.get_library_playlists()
		result: List[Playlist] = []
		for p in playlists:
			result.append(
				Playlist(
					provider_id=p.get("playlistId") or p.get("browseId") or "",
					title=p.get("title") or "",
					description=None,
					tracks=[],
					raw=p,
				)
			)
		return result

	def get_playlist(self, playlist_id: str) -> Optional[Playlist]:
		assert self.yt is not None
		pl = self.yt.get_playlist(playlist_id, limit=None)
		if not pl:
			return None
		tracks: List[Track] = []
		for t in pl.get("tracks", []):
			album = (t.get("album") or {}).get("name") if t.get("album") else None
			duration_str = t.get("duration")
			duration_ms = None
			if duration_str and isinstance(duration_str, str):
				parts = duration_str.split(":")
				try:
					if len(parts) == 3:
						duration_ms = (int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])) * 1000
					elif len(parts) == 2:
						duration_ms = (int(parts[0]) * 60 + int(parts[1])) * 1000
				except Exception:
					pass
			tracks.append(
				Track(
					provider_id=t.get("videoId") or t.get("playlistItemId") or "",
					name=t.get("title") or "",
					album=album,
					isrc=None,
					duration_ms=duration_ms,
					raw=t,
				)
			)
		return Playlist(
			provider_id=pl.get("id") or pl.get("playlistId") or playlist_id,
			title=pl.get("title") or "",
			description=pl.get("description") or None,
			tracks=tracks,
			raw=pl,
		)

	def create_playlist(self, title: str, description: Optional[str]) -> Playlist:
		assert self.yt is not None
		pl_id = self.yt.create_playlist(title, description or "", privacy_status="PRIVATE")
		return Playlist(provider_id=pl_id, title=title, description=description, tracks=[])

	def add_tracks_to_playlist(self, playlist_id: str, track_ids: List[str]) -> None:
		assert self.yt is not None
		if not track_ids:
			return
		self.yt.add_playlist_items(playlist_id, track_ids)

	def search_track(self, *, name: str, album: Optional[str], isrc: Optional[str], duration_ms: Optional[int]) -> Optional[Track]:
		assert self.yt is not None
		results = self.yt.search(query=name, filter="songs")
		best: Optional[Track] = None
		best_score = -1.0
		for r in results:
			video_id = r.get("videoId")
			r_title = r.get("title") or ""
			r_album = (r.get("album") or {}).get("name") if r.get("album") else None
			r_duration = r.get("duration")
			r_duration_ms = None
			if r_duration and isinstance(r_duration, str):
				parts = r_duration.split(":")
				try:
					if len(parts) == 3:
						r_duration_ms = (int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])) * 1000
					elif len(parts) == 2:
						r_duration_ms = (int(parts[0]) * 60 + int(parts[1])) * 1000
				except Exception:
					pass
			if not video_id:
				continue
			if not album:
				album_ok = True
			else:
				album_ok = r_album is not None
			if is_potential_match(name, album, duration_ms, r_title, r_album, r_duration_ms):
				score = similarity(name, r_title)
				if score > best_score:
					best_score = score
					best = Track(provider_id=video_id, name=r_title, album=r_album, isrc=None, duration_ms=r_duration_ms, raw=r)
		return best

	def list_liked_tracks(self) -> List[Track]:
		assert self.yt is not None
		likes_playlist = self.yt.get_liked_songs(limit=None)
		tracks: List[Track] = []
		for t in likes_playlist.get("tracks", []):
			album = (t.get("album") or {}).get("name") if t.get("album") else None
			duration_str = t.get("duration")
			duration_ms = None
			if duration_str and isinstance(duration_str, str):
				parts = duration_str.split(":")
				try:
					if len(parts) == 3:
						duration_ms = (int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])) * 1000
					elif len(parts) == 2:
						duration_ms = (int(parts[0]) * 60 + int(parts[1])) * 1000
				except Exception:
					pass
			tracks.append(
				Track(
					provider_id=t.get("videoId") or "",
					name=t.get("title") or "",
					album=album,
					isrc=None,
					duration_ms=duration_ms,
					raw=t,
				)
			)
		return tracks

	def like_tracks(self, track_ids: List[str]) -> None:
		assert self.yt is not None
		for tid in track_ids:
			try:
				self.yt.rate_song(tid, "LIKE")
			except Exception:
				pass
