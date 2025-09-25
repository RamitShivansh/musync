from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional
from ..models import Playlist, Track


class Provider(ABC):
	@abstractmethod
	def name(self) -> str:
		...

	@abstractmethod
	def authenticate(self) -> None:
		...

	@abstractmethod
	def list_playlists(self) -> List[Playlist]:
		...

	@abstractmethod
	def get_playlist(self, playlist_id: str) -> Optional[Playlist]:
		...

	@abstractmethod
	def create_playlist(self, title: str, description: Optional[str]) -> Playlist:
		...

	@abstractmethod
	def add_tracks_to_playlist(self, playlist_id: str, track_ids: List[str]) -> None:
		...

	@abstractmethod
	def search_track(self, *, name: str, album: Optional[str], isrc: Optional[str], duration_ms: Optional[int]) -> Optional[Track]:
		...

	@abstractmethod
	def list_liked_tracks(self) -> List[Track]:
		...

	@abstractmethod
	def like_tracks(self, track_ids: List[str]) -> None:
		...
