"""Farm: does one player holding more of the team's farm go with winning? Rules: docs/plans/farm.md.

Run:  .venv/Scripts/python.exe -m flexreview.research.farm      runs the test once, and writes the usual farm per champion to data/farm.json
"""

from __future__ import annotations

import gzip
import json
from collections import defaultdict
from collections.abc import Iterator
from statistics import NormalDist

import numpy as np

from flexreview.farm import MINUTES, NEED
from flexreview.measure import state
from flexreview.paths import ROOT
from flexreview.research.draft import key_of

AT, PARTS, SEATS = 20, 5, ("top laner", "jungler", "mid laner", "bot laner")
RESULT, FACTS = ROOT / "reports" / "results" / "farm.json", ROOT / "data" / "farm.json"
WIDE = NormalDist().inv_cdf(1 - 0.025 / 5)  # standard errors for a 95% range shared by the five questions


def small(g: dict) -> dict:
    """The few numbers needed from one game."""
    fr = g["frames"]
    cs = [[fr[m][i][4] for i in range(10)] if m < len(fr) else None for m in MINUTES]
    return {"date": g["info"]["date"], "win": g["info"]["win"], "champs": [key_of(c) for c in g["info"]["champs"]], "cs": cs, "at": state(g, AT, True) if len(fr) > AT + 1 else None,
            "gold": [p[2] for p in fr[-1]], "damage": [sum(d[:3]) for d in g["info"]["dealt"]]}


def games() -> Iterator[dict]:
    for f in sorted((ROOT / "data" / "ranked").glob("part_*.jsonl.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as lines:
            yield from (small(json.loads(x)) for x in lines)


def shares(values: list[float]) -> np.ndarray:
    """Each of the ten as a percentage of their own team."""
    v = np.array(values, float).reshape(2, 5)
    return (100 * v / np.maximum(1, v.sum(1, keepdims=True))).ravel()


def usual(rows: list[tuple[int, str, float]]) -> dict[tuple[int, str], float]:
    """The average per role and champion, and per role under '*' for champions seen too rarely."""
    got: dict[tuple[int, str], list[float]] = defaultdict(list)
    for r, c, v in rows:
        got[r, c].append(v)
        got[r, "*"].append(v)
    return {k: float(np.mean(v)) for k, v in got.items() if k[1] == "*" or len(v) >= NEED}


def questions(all_games: list[dict]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The position, the five farm share differences (blue minus red), and whether blue won. One row per game, oldest first."""
    used = sorted((g for g in all_games if g["at"]), key=lambda g: g["date"])
    farm, hurt = ([shares(g[k] if k == "damage" else g["cs"][MINUTES.index(AT)]) for g in used] for k in ("cs", "damage"))
    part = np.arange(len(used)) * PARTS // len(used)
    extra = np.zeros((len(used), 5))
    for p in range(PARTS):
        mean = [usual([(i % 5, g["champs"][i], v[i]) for g, v, q in zip(used, table, part) if q != p for i in range(10)]) for table in (farm, hurt)]
        for n in np.flatnonzero(part == p):
            name = used[n]["champs"]
            over = [farm[n][i] - mean[0].get((i % 5, name[i]), mean[0][i % 5, "*"]) for i in range(10)]
            most = [max(range(t, t + 5), key=lambda i: mean[1].get((i % 5, name[i]), mean[1][i % 5, "*"])) for t in (0, 5)]
            extra[n] = [over[r] - over[r + 5] for r in range(4)] + [over[most[0]] - over[most[1]]]
    return np.array([g["at"] for g in used]), extra, np.array([g["win"] for g in used], float)


def effect(at: np.ndarray, extra: np.ndarray, won: np.ndarray) -> tuple[float, float]:
    """The weight on one farm share difference, with its standard error, the position and side held level."""
    scale = np.where(at.std(0) > 0, at.std(0), 1)  # a fact that is the same in every game, like Baron at minute 20, changes nothing
    x, b = np.column_stack([at / scale, np.ones(len(at)), extra]), np.zeros(at.shape[1] + 2)
    for _ in range(50):
        p = 1 / (1 + np.exp(-x @ b))
        h = (x * (p * (1 - p))[:, None]).T @ x + 1e-6 * np.eye(len(b))
        step = np.linalg.solve(h, x.T @ (won - p))
        b += step
        if np.abs(step).max() < 1e-9:
            break
    return float(b[-1]), float(np.linalg.inv(h)[-1, -1] ** 0.5)


def judge(at: np.ndarray, extra: np.ndarray, won: np.ndarray) -> dict:
    def points(w: float) -> float:
        return round(100 / (1 + float(np.exp(-5 * w))) - 50, 2)  # 5 more points of share, from a level game

    out, half = {}, len(won) // 2
    for k, name in enumerate((*SEATS, "biggest damage dealer")):
        w, se = effect(at, extra[:, k], won)
        halves = [effect(at[s], extra[s, k], won[s])[0] for s in (slice(0, half), slice(half, None))]
        low, high = w - WIDE * se, w + WIDE * se
        out[name] = {"points": points(w), "low": points(low), "high": points(high), "halves": [points(h) for h in halves], "spread": round(float(extra[:, k].std()), 1),
                     "pass": bool((low > 0 or high < 0) and halves[0] * halves[1] > 0)}
    return out


def facts(all_games: list[dict]) -> dict:
    """What a player on each champion usually has: CS by minute, and damage per gold at each 1% of games."""
    cs: dict[str, dict[int, list]] = defaultdict(lambda: defaultdict(list))
    rate: dict[str, list] = defaultdict(list)
    for g in all_games:
        for i in range(10):
            for key in (f"{i % 5}|{g['champs'][i]}", f"{i % 5}|*"):
                rate[key].append(g["damage"][i] / max(1, g["gold"][i]))
                for m, row in zip(MINUTES, g["cs"]):
                    if row:
                        cs[key][m].append(row[i])
    return {"games": len(all_games), "until": max(g["date"] for g in all_games), "cs": {k: [round(float(np.mean(v[m])), 1) if len(v[m]) >= NEED else None for m in MINUTES] for k, v in cs.items() if len(rate[k]) >= NEED},
            "rate": {k: np.round(np.percentile(v, range(101)), 3).tolist() for k, v in rate.items() if len(v) >= NEED}}


def main() -> None:
    if RESULT.exists():
        raise SystemExit("The farm test has already run. Its result is in reports/results/farm.json.")
    got = list(games())
    if len(got) < 20_000:
        raise SystemExit(f"{len(got)} games; the plan needs 20,000")
    table = json.dumps(facts(got))
    at, extra, won = questions(got)
    text = json.dumps({"games": len(won), "minute": AT, "effects": judge(at, extra, won)}, indent=1, allow_nan=False)  # stops here, saving nothing, if there is no answer
    FACTS.write_text(table, encoding="utf-8")
    RESULT.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
