"""Tilt: do we die again sooner than the game explains, and is the game after a loss worse? Rules: docs/plans/tilt.md.

Run:  .venv/Scripts/python.exe -m flexreview.research.tilt      runs once; writes data/tilt.json (team) and reports/private/tilt_players.md
"""

from __future__ import annotations

import json
import random
from bisect import bisect_right
from itertools import accumulate, pairwise

import numpy as np

from flexreview.measure import alone, win_chance
from flexreview.paths import ROOT
from flexreview.patterns import sessions
from flexreview.practice import change, rows, usuals
from flexreview.timeline import read

STEP, SOON = 10, 180  # seconds: how finely deaths are placed, and how soon after coming back counts as a chain
XP = (280, 660, 1140, 1720, 2400, 3180, 4060, 5040, 6120, 7300, 8580, 9960, 11440, 13020, 14700, 16480, 18360)  # for levels 2 to 18
WAIT = (10, 10, 12, 12, 14, 16, 20, 25, 28, 32.5, 35, 37.5, 40, 42.5, 45, 47.5, 50, 52.5)  # seconds dead at each level, before minute 15
SWEEPS, WARM, REDRAWS, ORDERS = 240, 40, 4000, 10_000
OUT = ROOT / "data" / "tilt.json"


def dead_for(xp: float, minute: float) -> float:
    """Seconds dead. The timer grows after minute 15, up to half as long again."""
    more = 0.85 * min(15, max(0, minute - 15)) + 0.6 * min(15, max(0, minute - 30)) + 2.9 * max(0, minute - 45)
    return WAIT[bisect_right(XP, xp)] * (1 + min(50, more) / 100)


def slices(g: dict) -> int:
    return int(max((len(g["frames"]) - 1) * 60, max((k[0] for k in g["kills"]), default=0)) // STEP) + 1


def spots(g: dict, wc: list[float]) -> np.ndarray:
    """For each slice of the game, one team's cell: minute (in threes) and win chance (in fifths)."""
    m = np.arange(slices(g)) * STEP // 60
    return np.minimum(m // 3, 13) * 5 + np.minimum(np.array(wc)[np.minimum(m, len(wc) - 1)] // 20, 4).astype(int)


def rates(teams: list[dict]) -> np.ndarray:
    """How deadly each minute and each win chance is, from every player, as one number per cell."""
    time, died = np.zeros((14, 5)), np.zeros((14, 5))
    for t in teams:
        time += np.bincount(t["cells"], minlength=70).reshape(14, 5)
        died += np.bincount(t["cells"][[s for p in t["deaths"] for s in p]], minlength=70).reshape(14, 5) if any(t["deaths"]) else 0
    a, b = np.ones((14, 1)), np.ones((1, 5))
    for _ in range(30):
        a = (died.sum(1, keepdims=True) + 0.5) / ((time * b).sum(1, keepdims=True) + 1)
        b = (died.sum(0, keepdims=True) + 0.5) / ((time * a).sum(0, keepdims=True) + 1)
    return (a * b).ravel()


def team(g: dict, us: int, model: list[float], number: int) -> dict:
    """One team in one game: when each of the five died (in slices) and when a player dead at each slice is back."""
    n = slices(g)
    deaths = [sorted(int(k[0] // STEP) for k in g["kills"] if k[2] == us + i + 1) for i in range(5)]
    back = []
    for i in range(5):
        xp = [f[us + i][3] for f in g["frames"]]
        back.append(list(accumulate((s + round(dead_for(xp[min(s * STEP // 60, len(xp) - 1)], s * STEP / 60) / STEP) for s in range(n)), max)))
    return {"game": number, "deaths": deaths, "back": back, "cells": spots(g, win_chance(g, us == 0, model))}


def chains(at: list[int], back: list[int]) -> int:
    return sum(b - back[a] <= SOON // STEP for a, b in pairwise(at))


def expected(at: list[int], back: list[int], weight: np.ndarray, rng: random.Random) -> float:
    """Average chains with the same number of deaths at random times: each death in turn is moved to any time the others allow."""
    if len(at) < 2:
        return 0.0
    c, at, total = [0.0, *np.cumsum(weight).tolist()], list(at), 0
    for sweep in range(SWEEPS):
        for j in range(len(at)):
            lo = back[at[j - 1]] if j else 0
            hi = bisect_right(back, at[j + 1]) if j + 1 < len(at) else len(back)  # back by the time the next one happens
            if lo < hi <= len(back) and c[hi] > c[lo]:
                at[j] = min(hi - 1, max(lo, bisect_right(c, c[lo] + rng.random() * (c[hi] - c[lo])) - 1))
        total += chains(at, back) if sweep >= WARM else 0
    return total / (SWEEPS - WARM)


def count(teams: list[dict], weights: np.ndarray, seed: int = 1) -> list[tuple]:
    """(game, seat, deaths, chains, expected chains) for every player."""
    rng = random.Random(seed)
    return [(t["game"], i, len(at), chains(at, t["back"][i]), expected(at, t["back"][i], weights[t["cells"]], rng)) for t in teams for i, at in enumerate(t["deaths"])]


def gap(found: list[tuple]) -> dict:
    """Real and expected share of deaths that start a chain, and the range of the difference from redrawing whole games."""
    ids = {g: i for i, g in enumerate(dict.fromkeys(r[0] for r in found))}
    x = np.zeros((len(ids), 3))
    for g, _, n, real, exp in found:
        x[ids[g]] += (n, real, exp)
    d = x[np.random.default_rng(1).integers(0, len(x), (REDRAWS, len(x)))].sum(1)
    low, high = np.percentile(100 * (d[:, 1] - d[:, 2]) / np.maximum(1, d[:, 0]), (2.5, 97.5))
    n, real, exp = x.sum(0)
    return {"deaths": int(n), "real": round(100 * real / max(1, n), 1), "expected": round(100 * exp / max(1, n), 1), "gap": round(100 * (real - exp) / max(1, n), 1), "low": round(float(low), 1), "high": round(float(high), 1)}


def after_loss(runs: list[list[dict]], seed: int = 1) -> dict:
    """The game after a loss minus the game after a win, for each measure, against the same sessions in random order."""
    rng, keys = np.random.default_rng(seed), ("deaths15", "cs15", "win")
    wins = [np.array([g["win"] for g in r], float) for r in runs]
    values = [np.array([[g[k] for k in keys] for g in r], float) for r in runs]

    def difference(orders: list[np.ndarray]) -> np.ndarray:
        before = np.concatenate([w[o][:-1] for w, o in zip(wins, orders)])
        now = np.concatenate([v[o][1:] for v, o in zip(values, orders)])
        return np.nanmean(now[before == 0], 0) - np.nanmean(now[before == 1], 0)

    real = difference([np.arange(len(w)) for w in wins])
    drawn = np.array([difference([rng.permutation(len(w)) for w in wins]) for _ in range(ORDERS)])
    middle = drawn.mean(0)
    p = (1 + (np.abs(drawn - middle) >= np.abs(real - middle)).sum(0)) / (ORDERS + 1)
    pairs = [(a["win"], b["win"]) for r in runs for a, b in pairwise(r)]
    third = [c["win"] for r in runs for a, b, c in zip(r, r[1:], r[2:]) if not a["win"] and not b["win"]]
    return {"after_loss": [sum(b for a, b in pairs if not a), sum(not a for a, _ in pairs)], "after_win": [sum(b for a, b in pairs if a), sum(a for a, _ in pairs)], "after_two": [sum(third), len(third)],
            "measures": {k: {"difference": round(float(real[i] - middle[i]), 3), "p": round(float(p[i]), 4), "pass": bool(p[i] < 0.05 / 3)} for i, k in enumerate(keys)}}


def main() -> None:
    if OUT.exists():
        raise SystemExit("The tilt test has already run. Its result is in data/tilt.json.")
    model = json.loads((ROOT / "reports" / "results" / "pro_benchmarks.json").read_text(encoding="utf-8"))["model"]
    games = sorted((read(f) for f in (ROOT / "data" / "stack").glob("*.json.gz")), key=lambda g: g["info"]["date"])
    seat = [0 if g["info"]["blue"] else 5 for g in games]
    ours, theirs = ([team(g, us if mine else 5 - us, model, i) for i, (g, us) in enumerate(zip(games, seat))] for mine in (True, False))
    weights = rates(ours + theirs)
    found = count(ours, weights)
    index = json.loads((ROOT / "data" / "pro_index.json").read_text(encoding="utf-8"))
    files = [f for i in dict.fromkeys(r["id"] for r in index if r["winner"] in ("1", "2")) if (f := ROOT / "data" / "pro" / f"{i}.json.gz").exists()]
    pros = [team(g, us, model, i) for i, f in enumerate(files) for g in [read(f)] for us in (0, 5)]
    chained, other = [], []
    for g, us, t in zip(games, seat, ours):
        for i in range(5):
            mine = sorted((k for k in g["kills"] if k[2] == us + i + 1), key=lambda k: k[0])
            for a, b in zip([None, *mine], mine):
                soon = a is not None and int(b[0] // STEP) - t["back"][i][int(a[0] // STEP)] <= SOON // STEP
                (chained if soon else other).append(alone(g, b, us))
    early = sum(int(b) < t["back"][i][a] - 1 for t in ours + theirs for i in range(5) for a, b in zip(t["deaths"][i], t["deaths"][i][1:]))
    usual = {k: usuals([r for g in games if (r := rows(g, k))]) for k in ("deaths15", "cs15")}
    each = [{"win": bool(g["info"]["win"]), **{k: change(r, usual[k]) if (r := rows(g, k)) else float("nan") for k in usual}} for g in games]
    us_gap = gap(found)
    out = {"games": len(games), "us": us_gap, "them": gap(count(theirs, weights)), "pros": gap(count(pros, rates(pros))), "pass": bool(us_gap["low"] > 0), "alone": [round(100 * float(np.mean(x)), 1) for x in (chained, other)],
           "dead too soon": early, "next": after_loss([[each[i] for i in r] for r in sessions([{"info": g["info"]} for g in games])])}
    who: dict[str, list] = {}
    for r in found:
        info = games[r[0]]["info"]
        if info["roster"][r[1]]:
            who.setdefault(info["names"][r[1]], []).append(r)
    text = json.dumps(out, indent=1)  # before anything is written, so a run is either complete or not there
    lines = ["# Death chains by player (private)", "", "How often a death was followed by another within 3 minutes of coming back, against the same deaths at random times.",
             "The range is what matters: if it includes 0, there is no clear sign either way. One player's numbers are small. Please pass these on one to one, not in the group.", "",
             "| Player | Deaths | Real | Expected | Gap | 95% range |", "|---|---|---|---|---|---|"]
    lines += [f"| {n} | {x['deaths']} | {x['real']}% | {x['expected']}% | {x['gap']:+} | {x['low']:+} to {x['high']:+} |" for n in sorted(who) if (x := gap(who[n]))["deaths"] >= 50]
    (ROOT / "reports" / "private" / "tilt_players.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
