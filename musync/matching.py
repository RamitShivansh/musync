from __future__ import annotations

from typing import Optional, Iterable
from rapidfuzz import fuzz


def _norm(s: Optional[str]) -> str:
	if not s:
		return ""
	return s.strip().lower()


def similarity(a: str, b: str) -> float:
	return float(fuzz.token_set_ratio(_norm(a), _norm(b))) / 100.0


def is_potential_match(
	name_a: str,
	album_a: Optional[str],
	duration_ms_a: Optional[int],
	name_b: str,
	album_b: Optional[str],
	duration_ms_b: Optional[int],
	name_threshold: float = 0.85,
	album_threshold: float = 0.75,
	duration_tolerance_ms: int = 3000,
) -> bool:
	name_ok = similarity(name_a, name_b) >= name_threshold
	album_ok = True if not album_a or not album_b else similarity(album_a, album_b) >= album_threshold
	if duration_ms_a is None or duration_ms_b is None:
		duration_ok = True
	else:
		duration_ok = abs(duration_ms_a - duration_ms_b) <= duration_tolerance_ms
	return name_ok and album_ok and duration_ok


def pick_best_match(
	candidate_pairs: Iterable[tuple[dict, float]]
) -> Optional[dict]:
	best_item = None
	best_score = -1.0
	for item, score in candidate_pairs:
		if score > best_score:
			best_score = score
			best_item = item
	return best_item
