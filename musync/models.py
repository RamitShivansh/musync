from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


@dataclass
class Track:
	provider_id: str
	name: str
	album: Optional[str]
	isrc: Optional[str]
	duration_ms: Optional[int]
	# provider-specific raw payload for debugging
	raw: Dict[str, Any] = field(default_factory=dict)

	def as_export(self) -> Dict[str, Any]:
		return {
			"provider_id": self.provider_id,
			"name": self.name,
			"album": self.album,
			"isrc": self.isrc,
			"duration_ms": self.duration_ms,
		}


@dataclass
class Playlist:
	provider_id: str
	title: str
	description: Optional[str]
	tracks: List[Track] = field(default_factory=list)
	raw: Dict[str, Any] = field(default_factory=dict)

	def as_export(self) -> Dict[str, Any]:
		return {
			"provider_id": self.provider_id,
			"title": self.title,
			"description": self.description,
			"tracks": [t.as_export() for t in self.tracks],
		}
