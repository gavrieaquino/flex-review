"""Prices for the plays of one game, in points of win chance. Plan: docs/plans/decision_coach.md.

A price is the win chance just after a play minus just before it. It shows what usually follows such a play, not what caused the result.
Nothing here adds up a player's prices or ranks players: a death often starts with someone else's mistake, and a sum would hide that.
"""

from __future__ import annotations

from collections.abc import Callable, Collection

import numpy as np

from flexreview.moments import clock
from flexreview.players import n_of
from flexreview.research.coach import plays

SMALLEST = 2.0  # points; smaller prices are not shown to a player


def price_plays(g: dict, chance: Callable[[np.ndarray], np.ndarray], allowed: Collection[str]) -> list[dict]:
    """One record per play whose kind passed the check. `chance` gives blue's win chance; the price is from the side that gained."""
    found = [p for p in plays(g) if p[1] in allowed]
    if not found:
        return []
    p = np.asarray(chance(np.stack([x[4] for x in found] + [x[5] for x in found])), dtype=float)
    moves = 100 * (p[len(found):] - p[:len(found)])
    out = []
    for (sec, kind, side, e, *_), move in zip(found, moves):
        death = kind.startswith("death")
        out.append({"second": sec, "kind": kind, "side": side, "price": float(-move if side else move), "victim": e[2] if death else None,
                    "sharers": [i for i in (e[1], *e[3]) if 1 <= i <= 10] if death else []})
    return out


def player_lines(plays: list[dict], us: int) -> list[dict]:
    """For each of our five (us = 0 blue, 5 red): their most costly death and most valuable share of a kill, or None."""

    def top(found: list[tuple[float, float]]) -> dict | None:
        points, sec = max(found, key=lambda x: x[0], default=(0.0, 0.0))
        return {"second": sec, "points": round(points)} if points >= SMALLEST else None

    return [{"death": top([(p["price"], p["second"]) for p in plays if p["victim"] == me]),
             "kill": top([(p["price"] / len(p["sharers"]), p["second"]) for p in plays if me in p["sharers"]])} for me in range(us + 1, us + 6)]


def team_costs(plays: list[dict], us: int) -> dict[str, dict[str, float]]:
    """For each kind of play, the points our team gained and lost over the game, and the net. Small plays count here too."""
    out: dict[str, dict[str, float]] = {}
    for p in plays:
        ours = p["price"] if p["side"] == (us == 5) else -p["price"]
        row = out.setdefault(p["kind"], {"net": 0.0, "gains": 0.0, "losses": 0.0})
        row["net"] += ours
        row["gains" if ours > 0 else "losses"] += abs(ours)
    return out


def season_costs(games: list[dict[str, dict[str, float]]]) -> list[dict]:
    """Average points lost per game for each kind, most costly first. A game without that kind of play counts as zero."""
    kinds = dict.fromkeys(k for g in games for k in g)
    rows = [{"kind": k, "loss": sum(g[k]["losses"] for g in games if k in g) / len(games), "games": len(games)} for k in kinds]
    return sorted(rows, key=lambda r: -r["loss"])


def death_text(line: dict) -> str:
    return f"{clock(line['second'])}, your death: {n_of(line['points'], 'point')} of win chance"


def kill_text(line: dict) -> str:
    return f"{clock(line['second'])}, kill you shared in: {n_of(line['points'], 'point')}"


def team_text(kind: str, row: dict[str, float]) -> str:
    return f"{kind[0].upper()}{kind[1:]}: {n_of(row['gains'], 'point')} gained, {row['losses']:.0f} lost"


def season_text(row: dict) -> str:
    return f"{row['kind'][0].upper()}{row['kind'][1:]}: {n_of(row['loss'], 'point')} lost per game, over {n_of(row['games'], 'game')}"
