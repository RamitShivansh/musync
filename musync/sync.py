from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional, Tuple
from .models import Playlist, Track
from .matching import is_potential_match


class SyncStats:
	def __init__(self) -> None:
		self.added_track_ids: List[str] = []
		self.missing_tracks: List[Track] = []
		self.new_tracks: List[Track] = []
		self.songs_with_no_albums: List[Track] = []
		self.conversion_attempts: int = 0
		self.conversion_success: int = 0

	def conversion_rate(self) -> float:
		if self.conversion_attempts == 0:
			return 0.0
		return self.conversion_success / self.conversion_attempts


def ensure_playlist(dest_provider, title: str, description: Optional[str]) -> Playlist:
	for pl in dest_provider.list_playlists():
		if pl.title == title:
			return pl
	return dest_provider.create_playlist(title, description)


def find_match(dest_provider, track: Track) -> Optional[Track]:
	candidate = dest_provider.search_track(
		name=track.name,
		album=track.album,
		isrc=track.isrc,
		duration_ms=track.duration_ms,
	)
	return candidate


def sync_playlist(
	source_provider,
	dest_provider,
	source_playlist: Playlist,
	like_all: bool,
	debug_dir: Optional[str],
) -> SyncStats:
	stats = SyncStats()
	dest_playlist = ensure_playlist(dest_provider, source_playlist.title, source_playlist.description)
	current_dest = dest_provider.get_playlist(dest_playlist.provider_id)
	current_ids = set((t.provider_id for t in (current_dest.tracks if current_dest else [])))
	to_add: List[str] = []
	for t in source_playlist.tracks:
		if not t.album:
			stats.songs_with_no_albums.append(t)
			continue
		stats.conversion_attempts += 1
		match = find_match(dest_provider, t)
		if match and match.provider_id not in current_ids:
			to_add.append(match.provider_id)
			stats.new_tracks.append(match)
			stats.conversion_success += 1
		else:
			stats.missing_tracks.append(t)
	if to_add:
		dest_provider.add_tracks_to_playlist(dest_playlist.provider_id, to_add)
		stats.added_track_ids.extend(to_add)
	if like_all and to_add:
		dest_provider.like_tracks(to_add)
	if debug_dir:
		Path(debug_dir).mkdir(parents=True, exist_ok=True)
		(Path(debug_dir) / "conversion_rate.json").write_text(json.dumps({"success": stats.conversion_success, "attempts": stats.conversion_attempts, "rate": stats.conversion_rate()}, indent=2))
		(Path(debug_dir) / "missing_songs.json").write_text(json.dumps([t.as_export() for t in stats.missing_tracks], indent=2))
		(Path(debug_dir) / "new_songs.json").write_text(json.dumps([t.as_export() for t in stats.new_tracks], indent=2))
		(Path(debug_dir) / "songs_with_no_albums.json").write_text(json.dumps([t.as_export() for t in stats.songs_with_no_albums], indent=2))
	return stats


def sync_likes(source_provider, dest_provider, like_all: bool) -> None:
	source_likes = source_provider.list_liked_tracks()
	to_like: List[str] = []
	for t in source_likes:
		match = find_match(dest_provider, t)
		if match:
			to_like.append(match.provider_id)
	if like_all and to_like:
		dest_provider.like_tracks(to_like)
