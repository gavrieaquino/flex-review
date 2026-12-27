"""Do pro champion numbers say anything about games at our rank, on top of our own champion strength? Plan: docs/plans/draft.md. Runs once.

Run:  .venv/Scripts/python.exe -m flexreview.research.pro_picks
"""

from __future__ import annotations

import json
from collections import Counter

import numpy as np
import polars as pl

from flexreview.paths import ROOT
from flexreview.research.draft import better, champions, error, fit, key_of, learn_facts, one_hot, ranked, sigmoid
from flexreview.research.draft_room import CHECKS, PENALTY, table
from flexreview.research.pro_levers import MAJOR, RAW, load

RESULT, ORDER = ROOT / "reports" / "results" / "pro_picks.json", ("top", "jng", "mid", "bot", "sup")
SAME = {"renataglasc": "renata", "wukong": "monkeyking", "nunuwillump": "nunu"}  # the pro files and Riot name these differently


def pro_key(name: str) -> str:
    return SAME.get(key_of(name), key_of(name))


def pro_games() -> tuple[list[dict], np.ndarray, Counter]:
    """This year's major league drafts with the rating gap before each game, and how many games each champion was picked or banned in."""
    d = pl.read_csv(RAW / "2026_LoL_esports_match_data_from_OraclesElixir.csv", columns=["gameid", "league", "side", "position", "champion", *(f"ban{i}" for i in range(1, 6))], infer_schema_length=0)
    d = d.filter(pl.col("league").is_in(MAJOR)).unique(["gameid", "side", "position"], keep="first")
    seats: dict[str, dict] = {}
    seen: dict[str, set] = {}
    for r in d.iter_rows(named=True):
        if r["position"] in ORDER and r["champion"]:
            seats.setdefault(r["gameid"], {})[(r["side"], r["position"])] = pro_key(r["champion"])
            seen.setdefault(r["gameid"], set()).add(pro_key(r["champion"]))
        elif r["position"] == "team":
            seen.setdefault(r["gameid"], set()).update(pro_key(r[f"ban{i}"]) for i in range(1, 6) if r[f"ban{i}"])
    known = {r["gameid"]: r for r in load().select("gameid", "elo", "result").iter_rows(named=True)}
    games, gap = [], []
    for k, s in sorted(seats.items()):
        if len(s) == 10 and k in known:
            games.append({"champs": [s[side, p] for side in ("Blue", "Red") for p in ORDER], "win": bool(known[k]["result"])})
            gap.append(known[k]["elo"])
    return games, np.array(gap, dtype=float), Counter(c for k in seen if k in known for c in seen[k])


def pro_numbers(games: list[dict], gap: np.ndarray, seen: Counter) -> dict[str, tuple[float, float]]:
    """For each champion: strength with rating and side held level, and how often it is picked or banned, on a log scale."""
    names = sorted({c for g in games for c in g["champs"]})
    x = np.column_stack([one_hot(games, names), gap])
    pen = np.full(x.shape[1], float(PENALTY))
    pen[-2:] = 1e-6
    power = dict(zip(names, fit(x, np.array([g["win"] for g in games], dtype=float), pen)[0].tolist()))
    return {c: (power.get(c, 0.0), float(np.log(0.005 + seen[c] / len(games)))) for c in {*names, *seen}}


def columns(games: list[dict], pro: dict[str, tuple[float, float]]) -> np.ndarray:
    """Blue's five champions minus red's. A champion pros never touched has no strength and the lowest popularity."""
    none = (0.0, float(np.log(0.005)))
    return np.array([np.sum([pro.get(c, none) for c in g["champs"][:5]], axis=0) - np.sum([pro.get(c, none) for c in g["champs"][5:]], axis=0) for g in games])


def judge(games: list[dict], info: dict[str, dict], pro: dict[str, tuple[float, float]]) -> dict:
    """Five blocks by date: today's percentage against the same with the pro numbers under champion strength."""
    y, block, extra = np.array([g["win"] for g in games], dtype=float), np.arange(len(games)) * 5 // len(games), columns(games, pro)
    extra = extra / extra.std(axis=0)
    use = {"today": [], "strength": [0], "popularity": [1], "both": [0, 1]}
    p, weight = {k: np.zeros(len(y)) for k in use}, []
    for b in range(5):
        a, z = block != b, block == b
        old, new = [g for g, k in zip(games, a) if k], [g for g, k in zip(games, z) if k]
        names, facts = sorted({c for g in old for c in g["champs"]}), learn_facts(old, info)
        x, x_new = table(old, names, facts, CHECKS), table(new, names, facts, CHECKS)
        for k, cols in use.items():
            pen = np.full(x.shape[1] + len(cols), 1e-6)
            pen[: len(names)] = PENALTY
            w = fit(np.column_stack([x, extra[a][:, cols]]), y[a], pen)[0]
            p[k][z] = sigmoid(np.column_stack([x_new, extra[z][:, cols]]) @ w)
            if k == "both":
                weight.append(w[-2:].tolist())
    old_error = error(p["today"], y)
    both = better(error(p["both"], y), old_error)
    return {"games": len(y), "both": both, **{f"{k} alone, for information": better(error(p[k], y), old_error) for k in ("strength", "popularity")},
            "weights by block, per usual gap": np.round(weight, 4).tolist(), "right": {k: round(float(((v > 0.5) == y).mean()), 4) for k, v in p.items()}, "pass": both["pass"]}


def main() -> None:
    if RESULT.exists():
        raise SystemExit(f"This test has already been run: {RESULT}. It runs once, so the answer can't be picked from several tries.")
    drafts, gap, seen = pro_games()
    r = {"pro games": len(drafts), **judge(ranked(), champions(), pro_numbers(drafts, gap, seen))}
    RESULT.write_text(json.dumps(r, indent=1, allow_nan=False), encoding="utf-8")
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
