from __future__ import annotations

import os
from typing import List, Optional
from spotipy import Spotify
from spotipy.oauth2 import SpotifyOAuth
from ..models import Playlist, Track
from ..matching import is_potential_match, similarity


class SpotifyProvider:
	def __init__(self, *, client_id: str, client_secret: str, redirect_uri: str = "http://127.0.0.1:8888/callback", scope: str = "playlist-read-private playlist-modify-private playlist-modify-public user-library-read user-library-modify") -> None:
		self.client_id = client_id
		self.client_secret = client_secret
		self.redirect_uri = redirect_uri
		self.scope = scope
		self.sp: Optional[Spotify] = None

	def name(self) -> str:
		return "spotify"

	def authenticate(self) -> None:
		self.sp = Spotify(auth_manager=SpotifyOAuth(client_id=self.client_id, client_secret=self.client_secret, redirect_uri=self.redirect_uri, scope=self.scope, open_browser=True))

	def list_playlists(self) -> List[Playlist]:
		assert self.sp is not None
		pls: List[Playlist] = []
		offset = 0
		while True:
			resp = self.sp.current_user_playlists(limit=50, offset=offset)
			for item in resp.get("items", []):
				pls.append(Playlist(provider_id=item.get("id") or "", title=item.get("name") or "", description=item.get("description") or None, tracks=[], raw=item))
			offset += len(resp.get("items", []))
			if resp.get("next") is None:
				break
		return pls

	def get_playlist(self, playlist_id: str) -> Optional[Playlist]:
		assert self.sp is not None
		resp = self.sp.playlist_items(playlist_id, additional_types=("track",), limit=100, offset=0)
		tracks: List[Track] = []
		while True:
			for it in resp.get("items", []):
				track = it.get("track") or {}
				if not track:
					continue
				album = (track.get("album") or {}).get("name")
				isrc = None
				# ISRC may be under external_ids
				ext_ids = track.get("external_ids") or {}
				isrc = ext_ids.get("isrc") if (ext_ids := track.get("external_ids")) else None
				duration_ms = track.get("duration_ms")
				tracks.append(Track(provider_id=track.get("id") or "", name=track.get("name") or "", album=album, isrc=isrc, duration_ms=duration_ms, raw=track))
			if resp.get("next"):
				resp = self.sp.next(resp)
			else:
				break
		pl_meta = self.sp.playlist(playlist_id, fields="id,name,description")
		return Playlist(provider_id=playlist_id, title=pl_meta.get("name") or "", description=pl_meta.get("description") or None, tracks=tracks, raw=pl_meta)

	def create_playlist(self, title: str, description: Optional[str]) -> Playlist:
		assert self.sp is not None
		me = self.sp.me()
		pl = self.sp.user_playlist_create(me.get("id"), name=title, public=False, description=description or "")
		return Playlist(provider_id=pl.get("id") or "", title=title, description=description, tracks=[], raw=pl)

	def add_tracks_to_playlist(self, playlist_id: str, track_ids: List[str]) -> None:
		assert self.sp is not None
		if not track_ids:
			return
		# Spotify expects URIs or IDs; IDs are fine
		for i in range(0, len(track_ids), 100):
			self.sp.playlist_add_items(playlist_id, items=track_ids[i:i+100])

	def search_track(self, *, name: str, album: Optional[str], isrc: Optional[str], duration_ms: Optional[int]) -> Optional[Track]:
		assert self.sp is not None
		# Prefer ISRC search if available
		if isrc:
			q = f"isrc:{isrc}"
			res = self.sp.search(q=q, type="track", limit=1)
			items = (res.get("tracks") or {}).get("items", [])
			if items:
				trk = items[0]
				return Track(provider_id=trk.get("id") or "", name=trk.get("name") or "", album=(trk.get("album") or {}).get("name"), isrc=isrc, duration_ms=trk.get("duration_ms"), raw=trk)
		# Fallback fuzzy using name; include album in query to improve results
		q = name
		if album:
			q = f"{name} album:{album}"
		res = self.sp.search(q=q, type="track", limit=10)
		best: Optional[Track] = None
		best_score = -1.0
		for trk in (res.get("tracks") or {}).get("items", []):
			r_name = trk.get("name") or ""
			r_album = (trk.get("album") or {}).get("name") or None
			r_duration = trk.get("duration_ms")
			if is_potential_match(name, album, duration_ms, r_name, r_album, r_duration):
				score = similarity(name, r_name)
				if score > best_score:
					best_score = score
					best = Track(provider_id=trk.get("id") or "", name=r_name, album=r_album, isrc=(trk.get("external_ids") or {}).get("isrc"), duration_ms=r_duration, raw=trk)
		return best

	def list_liked_tracks(self) -> List[Track]:
		assert self.sp is not None
		tracks: List[Track] = []
		offset = 0
		while True:
			resp = self.sp.current_user_saved_tracks(limit=50, offset=offset)
			items = resp.get("items", [])
			for it in items:
				track = it.get("track") or {}
				album = (track.get("album") or {}).get("name")
				isrc = (track.get("external_ids") or {}).get("isrc")
				tracks.append(Track(provider_id=track.get("id") or "", name=track.get("name") or "", album=album, isrc=isrc, duration_ms=track.get("duration_ms"), raw=track))
			offset += len(items)
			if resp.get("next") is None:
				break
		return tracks

	def like_tracks(self, track_ids: List[str]) -> None:
		assert self.sp is not None
		if not track_ids:
			return
		for i in range(0, len(track_ids), 50):
			self.sp.current_user_saved_tracks_add(track_ids[i:i+50])
