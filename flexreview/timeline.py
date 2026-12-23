"""Riot match timelines cut down to what the review uses. Pro games and the stack's games go through the same code.

Positions come once a minute, so anything here is accurate to about a minute. Players are 1-10: blue top, jungle, mid,
bot, support, then red in the same order (true for pro games; pull_stack.py reorders the stack's games to match).
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

ROLES = ("top", "jng", "mid", "bot", "sup")
PITS = {"DRAGON": (9866, 4414), "RIFTHERALD": (5007, 10471), "BARON_NASHOR": (5007, 10471), "HORDE": (5007, 10471)}


def compact(tl: dict, order: dict[int, int] | None = None) -> dict:
    """Keep positions, gold, XP and CS each minute, plus kills, towers and neutral objectives (times in seconds)."""
    tl = tl.get("info", tl)
    pid = (lambda i: i) if order is None else (lambda i: order.get(i, 0))
    frames = []
    for f in tl["frames"]:
        row: list = [None] * 10
        for p in f["participantFrames"].values():
            pos = p.get("position") or {}
            row[pid(p["participantId"]) - 1] = [pos.get("x"), pos.get("y"), p["totalGold"], p["xp"],
                                                p["minionsKilled"] + p["jungleMinionsKilled"]]
        frames.append(row)
    kills, towers, monsters = [], [], []
    for f in tl["frames"]:
        for e in f["events"]:
            t = e["timestamp"] / 1000
            if e["type"] == "CHAMPION_KILL":
                pos = e.get("position") or {}
                kills.append([t, pid(e.get("killerId", 0)), pid(e["victimId"]),
                              [pid(i) for i in e.get("assistingParticipantIds", [])], pos.get("x"), pos.get("y")])
            elif e["type"] == "BUILDING_KILL" and e.get("buildingType") == "TOWER_BUILDING":
                towers.append([t, 100 if e["teamId"] == 200 else 200, e.get("laneType"), e.get("towerType")])  # team that took it
            elif e["type"] == "ELITE_MONSTER_KILL":
                team = e.get("killerTeamId") or (100 if 1 <= e.get("killerId", 0) <= 5 else 200)
                monsters.append([t, team, e["monsterType"]])
    return taken_only({"frames": frames, "kills": kills, "towers": towers, "monsters": monsters})


def extras(tl: dict, order: dict[int, int]) -> dict:
    """What pricing a play needs on top: inhibitors [sec, team that took it] and the gold for each kill [sec, victim, bounty, shutdown]."""
    inhibitors, gold = [], []
    for e in (e for f in tl["info"]["frames"] for e in f["events"]):
        t = e["timestamp"] / 1000
        if e["type"] == "BUILDING_KILL" and e.get("buildingType") == "INHIBITOR_BUILDING":
            inhibitors.append([t, 100 if e["teamId"] == 200 else 200])
        elif e["type"] == "CHAMPION_KILL":
            gold.append([t, order.get(e["victimId"], 0), e.get("bounty", 0), e.get("shutdownBounty", 0)])
    return {"inhibitors": inhibitors, "kill_gold": gold}


def taken_only(game: dict) -> dict:
    """Riot logs a monster that despawns as killed by team 300 (seen with leftover Void Grubs). Nobody took those."""
    game["monsters"] = [m for m in game["monsters"] if m[1] in (100, 200)]
    return game


def save(path: Path, game: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(game, separators=(",", ":")).encode()))


def read(path: Path) -> dict:
    return taken_only(json.loads(gzip.decompress(path.read_bytes())))


def zone(x: float | None, y: float | None) -> str:
    """Where a player stands: base, top, mid, bot, or jungle (river included)."""
    if x is None or y is None:
        return "none"
    if x + y < 7000 and x < 4500 and y < 4500 or x + y > 22600 and x > 10300 and y > 10300:
        return "base"
    if x < 2200 or y > 12700:
        return "top"
    if y < 2200 or x > 12700:
        return "bot"
    if abs(x - y) < 1700:
        return "mid"
    return "jungle"


def near(p: list, spot: tuple[float, float], radius: float = 3500) -> bool:
    return p[0] is not None and (p[0] - spot[0]) ** 2 + (p[1] - spot[1]) ** 2 <= radius**2
