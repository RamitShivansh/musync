from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
import jwt
import requests
from ..models import Playlist, Track
from ..matching import is_potential_match, similarity


APPLE_API_BASE = "https://api.music.apple.com"


@dataclass
class AppleAuth:
	team_id: str
	key_id: str
	private_key: str
	storefront: str
	user_token: Optional[str]

	def build_developer_token(self) -> str:
		now = int(time.time())
		payload = {
			"iss": self.team_id,
			"iat": now,
			"exp": now + 3600,
		}
		return jwt.encode(payload, self.private_key, algorithm="ES256", headers={"kid": self.key_id})


class AppleMusicProvider:
	def __init__(self, auth: AppleAuth) -> None:
		self.auth = auth
		self.dev_token: Optional[str] = None

	def name(self) -> str:
		return "apple-music"

	def authenticate(self) -> None:
		self.dev_token = self.auth.build_developer_token()
		if not self.auth.user_token:
			raise RuntimeError("Apple Music requires a user token. Pass --apple-user-token.")

	def _headers(self) -> Dict[str, str]:
		assert self.dev_token is not None
		headers = {
			"Authorization": f"Bearer {self.dev_token}",
		}
		if self.auth.user_token:
			headers["Music-User-Token"] = self.auth.user_token
		return headers

	def list_playlists(self) -> List[Playlist]:
		url = f"{APPLE_API_BASE}/v1/me/library/playlists"
		r = requests.get(url, headers=self._headers())
		r.raise_for_status()
		data = r.json()
		result: List[Playlist] = []
		for item in data.get("data", []):
			attr = item.get("attributes", {})
			result.append(
				Playlist(
					provider_id=item.get("id") or "",
					title=attr.get("name") or "",
					description=attr.get("description") or None,
					tracks=[],
					raw=item,
				)
			)
		return result

	def get_playlist(self, playlist_id: str) -> Optional[Playlist]:
		url = f"{APPLE_API_BASE}/v1/me/library/playlists/{playlist_id}/tracks"
		r = requests.get(url, headers=self._headers(), params={"limit": 100})
		if r.status_code == 404:
			return None
		r.raise_for_status()
		tracks: List[Track] = []
		for t in r.json().get("data", []):
			attr = t.get("attributes", {})
			duration_ms = attr.get("durationInMillis")
			album = attr.get("albumName")
			isrc = attr.get("playParams", {}).get("isrc") or attr.get("isrc")
			tracks.append(
				Track(
					provider_id=t.get("id") or "",
					name=attr.get("name") or "",
					album=album,
					isrc=isrc,
					duration_ms=duration_ms,
					raw=t,
				)
			)
		# Fetch playlist metadata
		url_pl = f"{APPLE_API_BASE}/v1/me/library/playlists/{playlist_id}"
		r_pl = requests.get(url_pl, headers=self._headers())
		r_pl.raise_for_status()
		pl_data = r_pl.json().get("data", [{}])[0]
		attr_pl = pl_data.get("attributes", {})
		return Playlist(provider_id=playlist_id, title=attr_pl.get("name") or "", description=attr_pl.get("description") or None, tracks=tracks, raw=pl_data)

	def create_playlist(self, title: str, description: Optional[str]) -> Playlist:
		url = f"{APPLE_API_BASE}/v1/me/library/playlists"
		payload = {
			"attributes": {
				"name": title,
				"description": description or "",
			}
		}
		r = requests.post(url, headers=self._headers(), json=payload)
		r.raise_for_status()
		pl = r.json().get("data", [{}])[0]
		return Playlist(provider_id=pl.get("id") or "", title=title, description=description, tracks=[], raw=pl)

	def add_tracks_to_playlist(self, playlist_id: str, track_ids: List[str]) -> None:
		if not track_ids:
			return
		url = f"{APPLE_API_BASE}/v1/me/library/playlists/{playlist_id}/tracks"
		payload = {"data": [{"id": tid, "type": "songs"} for tid in track_ids]}
		r = requests.post(url, headers=self._headers(), json=payload)
		r.raise_for_status()

	def _search_catalog(self, term: str) -> List[Dict[str, Any]]:
		url = f"{APPLE_API_BASE}/v1/catalog/{self.auth.storefront}/search"
		params = {"term": term, "types": "songs", "limit": 25}
		r = requests.get(url, headers=self._headers(), params=params)
		r.raise_for_status()
		return r.json().get("results", {}).get("songs", {}).get("data", [])

	def search_track(self, *, name: str, album: Optional[str], isrc: Optional[str], duration_ms: Optional[int]) -> Optional[Track]:
		# Prefer ISRC search
		if isrc:
			url = f"{APPLE_API_BASE}/v1/catalog/{self.auth.storefront}/songs"
			r = requests.get(url, headers=self._headers(), params={"filter[isrc]": isrc})
			r.raise_for_status()
			items = r.json().get("data", [])
			if items:
				it = items[0]
				attr = it.get("attributes", {})
				return Track(
					provider_id=it.get("id") or "",
					name=attr.get("name") or "",
					album=(attr.get("albumName") or None),
					isrc=isrc,
					duration_ms=attr.get("durationInMillis"),
					raw=it,
				)
		# Fallback fuzzy search
		candidates = self._search_catalog(name)
		best: Optional[Track] = None
		best_score = -1.0
		for it in candidates:
			attr = it.get("attributes", {})
			r_name = attr.get("name") or ""
			r_album = attr.get("albumName") or None
			r_duration_ms = attr.get("durationInMillis")
			if is_potential_match(name, album, duration_ms, r_name, r_album, r_duration_ms):
				score = similarity(name, r_name)
				if score > best_score:
					best_score = score
					best = Track(
						provider_id=it.get("id") or "",
						name=r_name,
						album=r_album,
						isrc=attr.get("isrc"),
						duration_ms=r_duration_ms,
						raw=it,
					)
		return best

	def list_liked_tracks(self) -> List[Track]:
		url = f"{APPLE_API_BASE}/v1/me/ratings/songs"
		r = requests.get(url, headers=self._headers())
		if r.status_code == 403:
			return []
		r.raise_for_status()
		result: List[Track] = []
		for it in r.json().get("data", []):
			relationships = it.get("relationships", {})
			song = (relationships.get("songs") or {}).get("data", [{}])[0]
			attr = song.get("attributes", {})
			result.append(
				Track(
					provider_id=song.get("id") or "",
					name=attr.get("name") or "",
					album=attr.get("albumName") or None,
					isrc=attr.get("isrc"),
					duration_ms=attr.get("durationInMillis"),
					raw=it,
				)
			)
		return result

	def like_tracks(self, track_ids: List[str]) -> None:
		if not track_ids:
			return
		url = f"{APPLE_API_BASE}/v1/me/ratings/songs"
		payload = {"data": [{"id": tid, "type": "songs", "attributes": {"value": 1}} for tid in track_ids]}
		r = requests.post(url, headers=self._headers(), json=payload)
		if r.status_code in (403, 404):
			return
		r.raise_for_status()
