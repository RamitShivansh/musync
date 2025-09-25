from __future__ import annotations

import json
from pathlib import Path
from typing import List
from .models import Playlist, Track


def export_playlists(path: str, playlists: List[Playlist]) -> None:
	data = [pl.as_export() for pl in playlists]
	Path(path).write_text(json.dumps(data, indent=2))


def import_playlists(path: str) -> List[Playlist]:
	raw = json.loads(Path(path).read_text())
	result: List[Playlist] = []
	for pl in raw:
		tracks = [Track(provider_id=t.get("provider_id", ""), name=t.get("name", ""), album=t.get("album"), isrc=t.get("isrc"), duration_ms=t.get("duration_ms"), raw=t) for t in pl.get("tracks", [])]
		result.append(Playlist(provider_id=pl.get("provider_id", ""), title=pl.get("title", ""), description=pl.get("description"), tracks=tracks, raw=pl))
	return result
