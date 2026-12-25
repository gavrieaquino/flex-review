"""The team's win streak: Ranked Flex games with at least three of the roster on one team, wins in a row up to the newest.

The rest of the review keeps its own rule (`min_together` in stack.json), so these games live in their own small file,
data/streak.json, with only a date, a result and how many of us played. pull_stack.py keeps it up to date.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from flexreview.paths import ROOT

FILE, TOGETHER, FLEX = ROOT / "data" / "streak.json", 3, 440


def result(match: dict, ours: set[str]) -> dict | None:
    """The game from our side, or None if it doesn't count: not Ranked Flex, a remake, or fewer than three of us on one team."""
    info = match["info"]
    if info["queueId"] != FLEX or any(p.get("gameEndedInEarlySurrender") for p in info["participants"]):
        return None
    for team in (100, 200):
        side = [p for p in info["participants"] if p["teamId"] == team]
        if (n := sum(p["puuid"] in ours for p in side)) >= TOGETHER:
            return {"date": info["gameCreation"], "win": bool(side[0]["win"]), "together": n}
    return None


def update(ids: list[str], ours: set[str], fetch: Callable[[str], dict | None], file: Path = FILE) -> None:
    """Look up the games not seen before. A game that doesn't count is remembered as null, so it is asked for once."""
    seen = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    file.parent.mkdir(parents=True, exist_ok=True)
    for m in ids:
        if m not in seen and (match := fetch(m)):
            seen[m] = result(match, ours)
            file.write_text(json.dumps(seen), encoding="utf-8")  # after each game, so a stopped download keeps its place


def streak(seen: dict[str, dict | None]) -> dict | None:
    """Wins in a row now, the longest run so far, and the newest game's date. None without games."""
    games = sorted((g for g in seen.values() if g), key=lambda g: g["date"])
    if not games:
        return None
    now = best = 0
    for g in games:
        now = now + 1 if g["win"] else 0
        best = max(best, now)
    return {"now": now, "best": best, "games": len(games), "date": games[-1]["date"]}
