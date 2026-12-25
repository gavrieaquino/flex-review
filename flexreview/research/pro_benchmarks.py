"""The yardstick for the one-game report, built from pro timelines.

1. A win-chance model: from gold, XP, towers, dragons and Baron at a given minute, how often do pro teams win from here?
   Fit on the earlier two thirds of the season, checked on the last third, then refit on all of it.
2. For each measure, what the typical winning and the typical losing pro team did.
3. The average pro in each role: the same numbers the report counts for the stack's players.

Run:  .venv/Scripts/python.exe -m flexreview.research.pro_benchmarks      writes reports/results/pro_benchmarks.json
"""

from __future__ import annotations

import json

import numpy as np
import polars as pl

from flexreview.measure import MEASURES, measure, state
from flexreview.paths import ROOT
from flexreview.players import numbers
from flexreview.research.pro_levers import RAW
from flexreview.research.pro_map import load
from flexreview.timeline import ROLES


def rows(games: list[dict], wins: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    x, y, minute = [], [], []
    for g, w in zip(games, wins):
        for m in range(2, len(g["frames"])):
            for blue in (True, False):  # both teams' view; the last column is the side played
                x.append([*state(g, m, blue), 1.0 if blue else -1.0])
                y.append(w == blue)
                minute.append(m)
    return np.array(x), np.array(y, dtype=float), np.array(minute)


def fit(x: np.ndarray, y: np.ndarray, ridge: float = 1.0) -> np.ndarray:
    """No constant term, so swapping the teams swaps the answer. The side term keeps blue's advantage out of the other
    weights; the report leaves it out, so 50% means level whichever side was played."""
    scale = np.maximum(x.std(0), 1e-9)
    z, b = x / scale, np.zeros(x.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-z @ b))
        step = np.linalg.solve((z * (p * (1 - p))[:, None]).T @ z + ridge * np.eye(len(b)), z.T @ (y - p) - ridge * b)
        b += step
        if np.abs(step).max() < 1e-8:
            break
    return b / scale


def pro_players(by_id: dict) -> dict:
    """Average and spread of every player number by role, and CS minute by minute. Vision, wards and damage come from
    Oracle's Elixir for the same games, everything else from the timelines."""
    ends = {"cs": "total cs", "vision": "visionscore", "pinks": "controlwardsbought", "damage": "damagetochampions"}
    d = pl.read_csv(RAW / "2026_LoL_esports_match_data_from_OraclesElixir.csv", infer_schema_length=0, columns=["gameid", "side", "position", *ends.values()])
    d = d.filter(pl.col("gameid").is_in(list(by_id)) & pl.col("position").is_in(list(ROLES)))
    end = {(x["gameid"], x["side"], x["position"]): {k: float(x[c]) for k, c in ends.items()} for x in d.iter_rows(named=True) if all(x[c] for c in ends.values())}
    seen: dict = {r: {} for r in ROLES}
    pace: dict = {r: [] for r in ROLES}
    for gid, g in by_id.items():
        stats = [end.get((gid, side, r)) for side in ("Blue", "Red") for r in ROLES]
        for i in range(10):
            for k, v in numbers(g, stats if all(stats) else None, i).items():
                seen[ROLES[i % 5]].setdefault(k, []).append(v)
            if len(g["frames"]) > 15:
                pace[ROLES[i % 5]].append([f[i][4] for f in g["frames"][:16]])
    return {r: {"mean": {k: round(float(np.mean(v)), 3) for k, v in seen[r].items()}, "sd": {k: round(float(np.std(v)), 3) for k, v in seen[r].items()},
                "games": {k: len(v) for k, v in seen[r].items()}, "cs_pace": np.round(np.mean(pace[r], axis=0), 1).tolist()} for r in ROLES}


def main() -> None:
    g, _, by_id = load()
    games, wins = [by_id[i] for i in g["id"]], g["result"].to_numpy()
    cut = len(games) * 2 // 3
    b = fit(*rows(games[:cut], wins[:cut])[:2])
    x, y, minute = rows(games[cut:], wins[cut:])
    p = 1 / (1 + np.exp(-x @ b))
    check = {"games": len(games) - cut, "from": g["date"][cut][:10], "log_loss": round(float(-np.mean(np.log(np.where(y == 1, p, 1 - p)))), 4),
             "by_chance": []}
    for lo in range(0, 100, 10):
        k = (100 * p >= lo) & (100 * p < lo + 10)
        check["by_chance"].append({"said": round(100 * float(p[k].mean()), 1), "won": round(100 * float(y[k].mean()), 1), "minutes": int(k.sum())})
    check["right_side"] = {m: round(100 * float(np.mean((p[minute == m] > 0.5) == (y[minute == m] == 1))), 1) for m in (5, 10, 15, 20, 25, 30)}

    typical: dict = {}
    both = [(measure(gm, blue), (w == 1) == blue) for gm, w in zip(games, wins) for blue in (True, False)]
    for key in MEASURES:
        won, lost = ([m[key] for m, w in both if w == side and m.get(key) is not None] for side in (True, False))
        typical[key] = {"winners": round(float(np.median(won)), 2), "losers": round(float(np.median(lost)), 2),
                        "all": [round(float(np.percentile(won + lost, q)), 2) for q in range(0, 101, 5)]}
    weights = fit(*rows(games, wins)[:2])
    out = {"games": len(games), "model": weights[:-1].tolist(), "blue_side": round(100 / (1 + float(np.exp(-weights[-1]))), 1), "check": check, "typical": typical, "players": pro_players(by_id)}
    (ROOT / "reports" / "results" / "pro_benchmarks.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(check), "blue side when level:", out["blue_side"], "blue won", round(100 * float(wins.mean()), 1))
    print({k: (v["winners"], v["losers"]) for k, v in typical.items()})


if __name__ == "__main__":
    main()
