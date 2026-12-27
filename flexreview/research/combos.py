"""Is a team more than its five champions? Team types, pairs on the same team, and counters in a role. Plan: docs/plans/draft.md.

Run:  .venv/Scripts/python.exe -m flexreview.research.combos power [games]   how big would an effect have to be to be found? (made-up results only)
      .venv/Scripts/python.exe -m flexreview.research.combos test    the real test, once
"""

from __future__ import annotations

import json
import sys
from itertools import combinations, combinations_with_replacement

import numpy as np

from flexreview.paths import ROOT
from flexreview.research.collect_more import OUT, PLACES
from flexreview.research.collect_ranked import load_all
from flexreview.research.draft import champions, error, fit, key_of, learn_facts, one_hot, ranked, sigmoid
from flexreview.research.draft_room import CHECKS, PENALTY, table

RESULT, LEAST = ROOT / "reports" / "results" / "combos.json", 50_000
WIDE = 2.394  # 95% ranges, widened for three questions
CAREFUL = (30, 100, 300, 1000, 3000, 10000)  # how much a small sample is pulled towards nothing


def new_games() -> list[dict]:
    games = [{**g, "champs": [key_of(c) for c in g["champs"]]} for p in PLACES for g in load_all(OUT / p)]
    return sorted(games, key=lambda g: g["date"])


def ranged() -> dict[str, bool]:
    from flexreview.poster import Art

    a = Art()
    return {a._key(c["id"]): c["stats"]["attackrange"] >= 400 for c in json.loads((a.dir / "championFull.json").read_text(encoding="utf-8"))["data"].values()}


def ids(games: list[dict], names: list[str]) -> np.ndarray:
    """Ten champion numbers a game, blue then red. A champion that isn't listed gets the last number."""
    at = {c: i for i, c in enumerate(names)}
    return np.array([[at.get(c, len(names)) for c in g["champs"]] for g in games])


def champion_part(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """What champion strength and side say about each game, on the log-odds scale."""
    pen = np.full(x.shape[1], float(PENALTY))
    pen[-1] = 1e-6
    return x @ fit(x, y, pen)[0]


# Same-team pairs and lane opponents: every combination has a number and a sign for whose side it is on.
def pair_ids(t: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    cols, sign = [], []
    for side, s in ((0, 1), (5, -1)):
        for i, j in combinations(range(side, side + 5), 2):
            low, high = np.minimum(t[:, i], t[:, j]), np.maximum(t[:, i], t[:, j])
            cols.append(low * n + high)
            sign.append(np.full(len(t), s))
    return np.array(cols).T, np.array(sign).T


def counter_ids(t: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    a, b = t[:, :5], t[:, 5:]
    return np.minimum(a, b) * n + np.maximum(a, b), np.where(a < b, 1, np.where(a > b, -1, 0))


def learn_table(cols: np.ndarray, sign: np.ndarray, y: np.ndarray, base: np.ndarray, careful: float, size: int) -> np.ndarray:
    """One number per combination: how much more it wins than its champions explain, pulled towards nothing when it is rare."""
    p = sigmoid(base)
    up = np.bincount(cols.ravel(), (sign * (y - p)[:, None]).ravel(), size)
    seen = np.bincount(cols.ravel(), (sign**2 * (p * (1 - p))[:, None]).ravel(), size)
    return up / (seen + careful)


def score(cols: np.ndarray, sign: np.ndarray, weight: np.ndarray) -> np.ndarray:
    return (weight[cols] * sign).sum(axis=1)


def facts_of(names: list[str], info: dict, far: dict, late: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Four facts a champion, each on the same scale: 0 is the usual champion. The extra last row is an unknown champion."""
    f = np.array([[info.get(c, {}).get("control", 0), far.get(c, False), info.get(c, {}).get("tank", False), late[i]] for i, c in enumerate(names)], dtype=float)
    often = np.bincount(t.ravel(), minlength=len(names) + 1)[: len(names)]
    mean = np.average(f, axis=0, weights=often)
    f = (f - mean) / np.sqrt(np.average((f - mean) ** 2, axis=0, weights=often))
    return np.vstack([f, np.zeros(4)])


def type_columns(t: np.ndarray, facts: np.ndarray) -> np.ndarray:
    """Products of two facts inside a team (blue minus red), then one fact against another across teams. Swapping the teams flips every sign."""
    a, b = (facts[t[:, s]].sum(axis=1) / 5**0.5 for s in (slice(0, 5), slice(5, 10)))
    inside = [a[:, i] * a[:, j] - b[:, i] * b[:, j] for i, j in combinations_with_replacement(range(4), 2)]
    across = [a[:, i] * b[:, j] - a[:, j] * b[:, i] for i, j in combinations(range(4), 2)]
    return np.array(inside + across).T


def lateness(x: np.ndarray, y: np.ndarray, minutes: np.ndarray) -> np.ndarray:
    """How much better each champion does in the longer half of games than in the shorter half."""
    pen, long_ = np.full(x.shape[1], float(PENALTY)), minutes >= np.median(minutes)
    pen[-1] = 1e-6
    return (fit(x[long_], y[long_], pen)[0] - fit(x[~long_], y[~long_], pen)[0])[:-1]


def learn(new: list[dict], ours: list[dict], info: dict, far: dict, y: np.ndarray | None = None) -> tuple[dict[str, np.ndarray], dict[str, float]]:
    """One number per draft on our own games for each question, learned from the new games only. The newest eighth of them chooses how careful to be."""
    names = sorted({c for g in new for c in g["champs"]})
    n, y = len(names) + 1, np.array([g["win"] for g in new], dtype=float) if y is None else y
    x, t, mine = one_hot(new, names), ids(new, names), ids(ours, names)
    base, cut = champion_part(x, y), len(new) * 7 // 8
    first = x[:cut] @ (w := fit(x[:cut], y[:cut], np.r_[np.full(len(names), float(PENALTY)), 1e-6])[0])
    then = x[cut:] @ w
    out, chosen = {}, {}
    for name, find in (("pairs", pair_ids), ("counters", counter_ids)):
        cols, sign = find(t, n)
        miss = {c: error(sigmoid(then + score(cols[cut:], sign[cut:], learn_table(cols[:cut], sign[:cut], y[:cut], first, c, n * n))), y[cut:]).mean() for c in CAREFUL}
        chosen[name] = min(miss, key=miss.get)
        out[name] = score(*find(mine, n), learn_table(cols, sign, y, base, chosen[name], n * n))
    minutes = np.array([g["minutes"] for g in new])
    facts = facts_of(names, info, far, lateness(x[:cut], y[:cut], minutes[:cut]), t)
    k = type_columns(t, facts)
    miss = {c: error(sigmoid(then + k[cut:] @ fit(k[:cut], y[:cut], float(c), first)[0]), y[cut:]).mean() for c in CAREFUL}
    chosen["types"] = min(miss, key=miss.get)
    facts = facts_of(names, info, far, lateness(x, y, minutes), t)
    out["types"] = type_columns(mine, facts) @ fit(type_columns(t, facts), y, float(chosen["types"]), base)[0]
    return out, chosen


def today(ours: list[dict], info: dict) -> list[tuple]:
    """The numbers behind today's percentage for five blocks by date: (learning rows, checking rows, learning table, checking table, champions)."""
    block, out = np.arange(len(ours)) * 5 // len(ours), []
    for b in range(5):
        old, new = [g for g, k in zip(ours, block) if k != b], [g for g, k in zip(ours, block) if k == b]
        names, facts = sorted({c for g in old for c in g["champs"]}), learn_facts(old, info)
        out.append((block != b, block == b, table(old, names, facts, CHECKS), table(new, names, facts, CHECKS), len(names)))
    return out


def judge(extra: np.ndarray, y: np.ndarray, blocks: list[tuple]) -> dict:
    """Today's percentage against the same with one more number."""
    e, p, q, weight = extra / max(1e-12, extra.std()), np.zeros(len(y)), np.zeros(len(y)), []
    for a, z, x, x_new, n in blocks:
        pen = np.r_[np.full(n, float(PENALTY)), np.full(x.shape[1] - n, 1e-6)]
        p[z] = sigmoid(x_new @ fit(x, y[a], pen)[0])
        w = fit(np.column_stack([x, e[a]]), y[a], np.r_[pen, 1e-6])[0]
        q[z] = sigmoid(np.column_stack([x_new, e[z]]) @ w)
        weight.append(float(w[-1]))
    d = error(q, y) - error(p, y)
    half = WIDE * d.std(ddof=1) / len(d) ** 0.5
    return {"old": float(error(p, y).mean()), "new": float(error(q, y).mean()), "difference": float(d.mean()), "low": float(d.mean() - half), "high": float(d.mean() + half),
            "weight by block": np.round(weight, 4).tolist(), "right": [round(float(((v > 0.5) == y).mean()), 4) for v in (p, q)], "pass": bool(d.mean() + half < 0 and min(weight) > 0)}


def power(ours: list[dict], info: dict, far: dict, sizes=(50_000, 100_000), effects=(0.0, 0.05, 0.1), seed: int = 1) -> dict:
    """Real drafts from our own server, made-up winners: pairs that matter by a random amount (0.05 is about 1.2 points of win chance)."""
    rng, names = np.random.default_rng(seed), sorted({c for g in ours for c in g["champs"]})
    n, blocks, out = len(names) + 1, today(ours, info), {}
    base = champion_part(one_hot(ours, names), np.array([g["win"] for g in ours], dtype=float))
    cols, sign = pair_ids(ids(ours, names), n)
    for size in sizes:
        for effect in effects:
            true = base + score(cols, sign, rng.normal(0, effect, n * n))
            pick = rng.integers(0, len(ours), size)
            y_new, y = (rng.random(size) < sigmoid(true[pick])).astype(float), (rng.random(len(ours)) < sigmoid(true)).astype(float)
            r = judge(learn([{**ours[i], "minutes": float(m)} for i, m in zip(pick, rng.normal(30, 5, size))], ours, info, far, y_new)[0]["pairs"], y, blocks)
            out[f"{size:,} new games, pairs worth {effect}"] = {k: r[k] for k in ("difference", "high", "right", "pass")}
            print(size, effect, out[f"{size:,} new games, pairs worth {effect}"], flush=True)
    return out


def main() -> None:
    what, info, far = sys.argv[1] if len(sys.argv) > 1 else "", champions(), ranged()
    if what == "power":
        power(ranked(), info, far, *([(int(sys.argv[2]),)] if len(sys.argv) > 2 else []))
    elif what == "test":
        if RESULT.exists():
            raise SystemExit(f"This test has already been run: {RESULT}. It runs once, so the answer can't be picked from several tries.")
        new, ours = new_games(), ranked()
        if len(new) < LEAST:
            raise SystemExit(f"Only {len(new):,} new games so far. The rule asks for at least {LEAST:,}.")
        extra, chosen = learn(new, ours, info, far)
        y, blocks = np.array([g["win"] for g in ours], dtype=float), today(ours, info)
        r = {"new games": len(new), "our server": len(ours), "how careful": chosen, **{k: judge(extra[k], y, blocks) for k in ("types", "pairs", "counters")}}
        RESULT.write_text(json.dumps(r, indent=1, allow_nan=False), encoding="utf-8")
        print(json.dumps(r, indent=1))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
