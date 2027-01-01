"""The deaths a player is asked to explain: where our win chance fell the most around them. Rules: docs/plans/own_deaths.md."""

from __future__ import annotations

import hashlib

from flexreview.deaths import AREAS, area, turned
from flexreview.measure import alone
from flexreview.moments import clock
from flexreview.replay import place
from flexreview.timeline import near

MOST, LEAST, AFTER = 3, 3.0, 2  # deaths a game, smallest fall in points, minutes after the last whole minute before the death


def code(date: float) -> str:
    """A name for a game that never changes and says nothing about it."""
    return hashlib.sha256(f"flex {date:.0f}".encode()).hexdigest()[:10]


def story(g: dict, k: list, us: int, champs: list[str]) -> str:
    """Where it happened, who did it and who was near."""
    _, killer, _, helpers, x, y = k
    parts = []
    if x is not None:
        name = AREAS[area(*turned(x, y, us))]
        parts.append(name[0].upper() + name[1:])
    parts.append((f"Killed by {champs[killer - 1]}" if killer else "Killed by a tower or minions") + (f" with {len(helpers)} helping" if helpers and killer else ""))
    if alone(g, k, us):
        parts.append("No teammate near")
    return ". ".join(parts) + "."


def facts(g: dict, k: list, us: int) -> dict:
    """What an answer can be held against: whose half it was, how many of them were in on the kill, and how many teammates were near at the closest minute."""
    t, killer, victim, helpers, x, y = k
    if x is None:
        return {"half": None, "hit": bool(killer) + len(helpers), "mates": None}
    spot, now = area(*turned(x, y, us)), g["frames"][min(len(g["frames"]) - 1, round(t / 60))]
    return {"half": "river" if spot.startswith("river") else spot.split("|")[1], "hit": bool(killer) + len(helpers), "mates": sum(near(now[us + i], (x, y), 3000) for i in range(5) if us + i + 1 != victim)}


def outnumbered(f: dict) -> bool:
    return f["mates"] is not None and f["hit"] > f["mates"] + 1


def died(g: dict, us: int, seat: int) -> dict:
    """Over all of this player's deaths in the game: how many, how many on their half and how many outnumbered."""
    found = [facts(g, k, us) for k in g["kills"] if k[2] == us + seat + 1]
    return {"n": len(found), "theirs": sum(f["half"] == "theirs" for f in found), "crowd": sum(map(outnumbered, found))}


def costly(g: dict, wc: list[float], us: int, seat: int, champs: list[str]) -> list[dict]:
    """Up to three deaths of our player in this seat (0-4), the biggest fall first chosen, then in the order they happened."""
    found = []
    for k in g["kills"]:
        if k[2] == us + seat + 1:
            m = min(int(k[0] // 60), len(wc) - 1)
            before, after = float(wc[m]), float(wc[min(m + AFTER, len(wc) - 1)])
            if before - after >= LEAST:
                found.append((before - after, {"t": round(k[0]), "at": clock(k[0]), "before": round(before), "after": round(after), "place": place(k[4], k[5]), "text": story(g, k, us, champs), **facts(g, k, us)}))
    return sorted((d for _, d in sorted(found, key=lambda x: -x[0])[:MOST]), key=lambda d: d["t"])
