"""Lane matchups (X into Y) and blind pick safety, from the ranked games. Plan: docs/plans/draft.md, "Matchups, blind picks and picking second".

The pull towards zero is chosen inside the oldest 16,000 games, and one test on the newest 4,000 decides whether any matchup is shown.
For review and practice between games. Associations, not causes.

Run:  .venv/Scripts/python.exe -m flexreview.research.matchups          the test itself. It refuses to run before all the games are saved
      .venv/Scripts/python.exe -m flexreview.research.matchups power    made-up results on the real picks: how often the test would pass, and how honest the ranges are
"""

from __future__ import annotations

import gzip
import json
import sys

import numpy as np

from flexreview.paths import ROOT
from flexreview.research.draft import CHECK, LEARN, PAIR, SEED, WIDE, better, error, key_of, one_hot, ranked, sigmoid, strength

PULLS = (50, 100, 200, 400, 800, 1600)  # games' worth of doubt to choose from
SEATED, WORST = 100, 0.2  # games a champion needs in a role for blind pick safety, and the share of its games that counts as bad matchups
RIDGES = (30, 100, 300, 1000, 3000)  # the same penalties as strength(), for the simulation
DRAWS, TRIAL = 400, 0.03  # TRIAL: the size of made-up matchup effects that yardstick() measures with
WIDER = 2.25  # standard errors for a champion's overall strength. The usual 1.96 held the truth only 91 to 92% of the time in the simulation
LEAST = 0.005  # true matchup effects are never taken to vary by less than half a point


def logit(p: float) -> float:
    return float(np.log(p / (1 - p)))


def lanes(games: list[dict]) -> tuple[list[tuple[int, str, str]], np.ndarray, np.ndarray]:
    """Every pair (role, X, Y) with X before Y in the alphabet, then for each game and role which pair it is, and +1 if blue has X, -1 if red does, 0 for a mirror."""
    at: dict[tuple[int, str, str], int] = {}
    pid, sign = np.zeros((len(games), 5), dtype=int), np.zeros((len(games), 5))
    for r, g in enumerate(games):
        for i in range(5):
            a, b = g["champs"][i], g["champs"][i + 5]
            pid[r, i] = at.setdefault((i, min(a, b), max(a, b)), len(at))
            sign[r, i] = (a < b) * 1.0 - (a > b)
    return list(at), pid, sign


def effects(pid: np.ndarray, sign: np.ndarray, off: np.ndarray, pull: float, size: int) -> tuple[np.ndarray, np.ndarray]:
    """Each pair's average distance from what strength says, in win chance and pulled towards zero, and its number of games. One number per pair, so Y into X is always minus X into Y."""
    n = np.bincount(pid.ravel(), np.abs(sign).ravel(), size)
    return np.bincount(pid.ravel(), (sign * off[:, None]).ravel(), size) / (n + pull), n


def nudge(pid: np.ndarray, sign: np.ndarray, eff: np.ndarray) -> np.ndarray:
    """What the five lanes add to blue's log-odds. Near an even game, one point of win chance is 0.04 in log-odds."""
    return 4 * (sign * eff[pid]).sum(axis=1)


def whole_range(new: np.ndarray, old: np.ndarray) -> dict:
    """better(), with the range widened for the plan's nine questions."""
    r = better(new, old)
    half = (r["high"] - r["low"]) / 2 * WIDE / 1.96
    return {**r, "low": r["difference"] - half, "high": r["difference"] + half, "pass": bool(r["difference"] + half < 0)}


def study(pid: np.ndarray, sign: np.ndarray, y: np.ndarray, learn: int, early: np.ndarray, full: np.ndarray, size: int, yard: tuple[float, float, float]) -> dict:
    """Choose the pull, refit on all the older games and test on the newest.

    `early` is each older game's log-odds from strength learned on the first 7/8 of them only, so the games that choose the pull have had no say in anything.
    `full` is every game's log-odds from strength learned on all the older games. `yard` is from yardstick(), and gives how much true effects vary (a variance, in win chance)."""
    cut = learn * 7 // 8
    late = slice(cut, learn)
    off = y[:cut] - sigmoid(early[:cut])

    def miss(pull: float) -> float:
        return float(error(sigmoid(early[late] + nudge(pid[late], sign[late], effects(pid[:cut], sign[:cut], off, pull, size)[0])), y[late]).mean())

    pull = min(PULLS, key=miss)
    eff, n = effects(pid[:learn], sign[:learn], y[:learn] - sigmoid(full[:learn]), pull, size)
    test = whole_range(error(sigmoid(full[learn:] + nudge(pid[learn:], sign[learn:], eff)), y[learn:]), error(sigmoid(full[learn:]), y[learn:]))
    none, unit, luck = yard
    return {"pull": pull, "eff": eff, "n": n, "test": test, "vary": max((excess(eff, n, pull) - none) / unit, LEAST**2), "vary_se": luck / unit}


class Quick:
    """fit() for many made-up results on the same games. The curvature is worked out once at even games, and a few more steps settle the weights."""

    def __init__(self, x: np.ndarray, ridge: float) -> None:
        self.x, self.pen = x, np.full(x.shape[1], float(ridge))
        self.pen[-1] = 1e-6
        self.inv = np.linalg.inv(x.T @ x / 4 + np.diag(self.pen))

    def fit(self, y: np.ndarray) -> np.ndarray:
        b = np.zeros(self.x.shape[1])
        for _ in range(4):
            b += self.inv @ (self.x.T @ (y - sigmoid(self.x @ b)) - self.pen * b)
        return b


def excess(eff: np.ndarray, n: np.ndarray, pull: float) -> float:
    """How much more the pairs' summed distances vary than luck alone would make them, over all pairs."""
    return float(((eff * (n + pull)) ** 2 - n / 4).sum())


def yardstick(quick: Quick, pid: np.ndarray, sign: np.ndarray, size: int, rng: np.random.Generator) -> tuple[float, float, float]:
    """What excess() comes to on these same picks when there are no matchup effects, how much it grows per unit of their variance, and how much luck moves it.

    Measured on made-up results. It can't be worked out from the counts alone, because learning champion strength from the same games soaks up part of every matchup."""
    got: dict[float, list[float]] = {0.0: [], TRIAL: []}
    for sd, values in got.items():
        for _ in range(40):
            y = (rng.random(len(pid)) < sigmoid(nudge(pid, sign, rng.normal(0, sd, size)))).astype(float)
            values.append(excess(*effects(pid, sign, y - sigmoid(quick.x @ quick.fit(y)), 0.5, size), 0.5))
    none = float(np.mean(got[0.0]))
    return none, (float(np.mean(got[TRIAL])) - none) / TRIAL**2, float(np.std(got[0.0], ddof=1))


def spread(n: np.ndarray, s: dict) -> np.ndarray:
    """Standard error of a pulled effect: what the pull takes off a true effect, plus luck in the pair's own games. True effects are taken to vary by one standard error more than estimated."""
    return np.sqrt((s["vary"] + s["vary_se"]) * s["pull"] ** 2 + n / 4) / (n + s["pull"])


def worst(eff: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Average effect over the worst fifth of a champion's games, going by opponent. The opponent on the border counts in part. Works on each row of `eff`."""
    order = np.argsort(eff, axis=-1)
    e, w = np.take_along_axis(eff, order, -1), n[order]
    part = WORST * n.sum()
    take = np.clip(part - (np.cumsum(w, axis=-1) - w), 0, w)
    return (take * e).sum(axis=-1) / part


def fair_cost(side: np.ndarray, k: np.ndarray, s: dict, rng: np.random.Generator) -> float:
    """The worst fifth's average effect, averaged over many draws of what the true effects could be.

    Picking the worst of plain averages makes the cost look too big, and picking the worst of pulled ones makes it look too small. Drawing corrects for both.
    The draws use the pull that fits how much effects vary (see yardstick), not the one that was tested."""
    n, fitting = s["n"][k], 0.25 / s["vary"]
    middle = side * s["eff"][k] * (n + s["pull"]) / (n + fitting)
    return float(worst(middle + 0.5 / np.sqrt(n + fitting) * rng.standard_normal((DRAWS, len(k))), n).mean())


def met(pairs: list[tuple[int, str, str]], n: np.ndarray) -> dict[tuple[int, str], tuple[np.ndarray, np.ndarray]]:
    """For each role and champion with enough games: which pairs it is in, and +1 or -1 for its side of them."""
    got: dict[tuple[int, str], list[tuple[int, int]]] = {}
    for k, (i, a, b) in enumerate(pairs):
        if n[k] > 0:
            got.setdefault((i, a), []).append((k, 1))
            got.setdefault((i, b), []).append((k, -1))
    out = {who: (np.array([k for k, _ in v]), np.array([s for _, s in v])) for who, v in got.items()}
    return {who: v for who, v in out.items() if n[v[0]].sum() >= SEATED}


def points(middle: float, half: float) -> dict[str, float]:
    return {"points": round(100 * middle, 2), "low": round(100 * (middle - half), 2), "high": round(100 * (middle + half), 2)}


def pair_table(pairs: list[tuple[int, str, str]], s: dict) -> dict[str, dict]:
    """Pairs with 50 or more games, from both sides. Range: the pulled effect, plus or minus 1.96 standard errors (see spread)."""
    out = {}
    for (i, a, b), e, n in zip(pairs, s["eff"], s["n"]):
        if n >= PAIR:
            half = 1.96 * float(spread(n, s))
            out[f"{i}|{a}|{b}"] = {**points(float(e), half), "games": int(n)}
            out[f"{i}|{b}|{a}"] = {**points(-float(e), half), "games": int(n)}
    return out


def blind_table(pairs: list[tuple[int, str, str]], s: dict, power: dict[str, float], doubt: dict[str, float], strong: bool, matched: bool) -> dict[str, dict]:
    """Champions with 100 or more games in a role. Overall strength is one number per champion, the same in every role, against an average champion.

    `cost` is negative when its bad matchups cost it points. A part whose test failed is None, and with both failed there is no table."""
    if not strong and not matched:
        return {}
    rng, out = np.random.default_rng(SEED), {}
    for (i, c), (k, side) in sorted(met(pairs, s["n"]).items()):
        lo, mid, hi = (round(100 * (float(sigmoid(np.array(power[c] + z * doubt[c]))) - 0.5), 2) if strong else None for z in (-WIDER, 0, WIDER))
        cost = round(100 * fair_cost(side, k, s, rng), 2) if matched else None
        out[f"{i}|{c}"] = {"points": mid, "low": lo, "high": hi, "games": int(s["n"][k].sum()), "cost": cost}
    return out


def run(games: list[dict], check: int = CHECK) -> tuple[dict, dict]:
    """The two tests, then the tables for whatever passed. Returns what the report may use, and a summary with no pair or champion in it."""
    old, y = games[:-check], np.array([g["win"] for g in games], dtype=float)
    learn, cut = len(old), len(old) * 7 // 8
    pairs, pid, sign = lanes(games)

    def odds(part: list[dict], power: dict[str, float], upto: int) -> np.ndarray:
        return one_hot(part, list(power)) @ np.array([*power.values(), logit(y[:upto].mean())])

    strong, power = strength(old, games[-check:])
    early = odds(old, strength(old[:cut], old[cut:])[1], cut)
    quick = Quick(one_hot(old, list(power)), strong["penalty"])
    yard = yardstick(quick, pid[:learn], sign[:learn], len(pairs), np.random.default_rng(SEED))
    s = study(pid, sign, y, learn, early, odds(games, power, learn), len(pairs), yard)
    doubt = dict(zip(power, np.sqrt(np.diag(quick.inv)).tolist()))
    matched = s["test"]["pass"]
    table = {"pass_strength": strong["pass"], "pass_matchups": matched, "pairs": pair_table(pairs, s) if matched else {}, "blind": blind_table(pairs, s, power, doubt, strong["pass"], matched)}
    return table, {"games": [learn, check], "strength": strong, "matchups": {**s["test"], "pull": s["pull"], "true effects vary by, in points": round(100 * s["vary"] ** 0.5, 2)}, "pairs seen": int((s["n"] > 0).sum()), "pairs with enough games": int((s["n"] >= PAIR).sum()),
                   "champions with enough games in a role": len(met(pairs, s["n"]))}


# ---------- made-up results on real picks: power, coverage and the bias in the cost

def picks() -> list[dict]:
    """Only the ten champions of each saved game. The result is thrown away on reading."""
    out = []
    for f in sorted((ROOT / "data" / "ranked").glob("part_*.jsonl.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as text:
            for t in text:
                g = json.loads(t)["info"]
                g.pop("win")
                out.append({"champs": [key_of(c) for c in g["champs"]]})
    return out


class Simulation:
    """The whole procedure, penalty choice included, on made-up results where the true effects are known."""

    def __init__(self, games: list[dict], learn: int, seed: int = SEED) -> None:
        self.rng, self.learn = np.random.default_rng(seed), learn
        names = sorted({c for g in games[:learn] for c in g["champs"]})
        self.pairs, self.pid, self.sign = lanes(games)
        self.x, cut = one_hot(games, names), learn * 7 // 8
        self.quick = {(upto, r): Quick(self.x[:upto], r) for upto in (cut * 7 // 8, cut, learn) for r in RIDGES}
        self.yard = {r: yardstick(self.quick[learn, r], self.pid[:learn], self.sign[:learn], len(self.pairs), self.rng) for r in RIDGES}
        self.square = np.linalg.pinv(self.x[:learn].T @ self.x[:learn])
        self.at = {c: i for i, c in enumerate(names)}
        self.first, self.second = (np.array([self.at.get(p[j], -1) for p in self.pairs]) for j in (1, 2))

    def weights(self, y: np.ndarray, inner: int, upto: int, end: int) -> tuple[np.ndarray, float]:
        """strength(): the penalty chosen on the last eighth, then a refit on everything up to `upto`."""
        ridge = min(RIDGES, key=lambda r: error(sigmoid(self.x[inner:end] @ self.quick[inner, r].fit(y[:inner])), y[inner:end]).mean())
        return self.quick[upto, ridge].fit(y[:upto]), ridge

    def once(self, sd: float, champ_sd: float = 2.0, detail: bool = True) -> dict:
        """One made-up season. `sd` and `champ_sd` are in points of win chance."""
        size, learn, cut = len(self.pairs), self.learn, self.learn * 7 // 8
        true, power = self.rng.normal(0, sd / 100, size), np.append(self.rng.normal(0, champ_sd / 25, len(self.at)), 0.0)
        z = self.x @ power + nudge(self.pid, self.sign, true)
        y = (self.rng.random(len(z)) < sigmoid(z)).astype(float)
        a, _ = self.weights(y, cut * 7 // 8, cut, cut)
        b, ridge = self.weights(y, cut, learn, learn)
        s = study(self.pid, self.sign, y, learn, self.x[:learn] @ a, self.x @ b, size, self.yard[ridge])
        out = {"pass": s["test"]["pass"], "pull": s["pull"], "sd": 100 * s["vary"] ** 0.5}
        if not detail:
            return out
        # the part of the matchups that shows up as champion strength belongs to strength, so take it out of the truth
        moved = self.square @ (self.x[:learn].T @ nudge(self.pid[:learn], self.sign[:learn], true))
        true, power = true - (moved[self.first] - moved[self.second]) / 4, power + moved
        listed = s["n"] >= PAIR
        e, t, half = s["eff"][listed], true[listed], 1.96 * spread(s["n"][listed], s)
        big = np.abs(e) >= np.quantile(np.abs(e), 0.9)
        out.update(covered=float((np.abs(e - t) <= half).mean()), covered_big=float((np.abs(e - t) <= half)[big].mean()), half=float(100 * half.mean()))
        seats, costs = met(self.pairs, s["n"]), []
        for k, side in seats.values():
            n = s["n"][k]
            costs.append([float(worst(side * v, n)) for v in (true[k], s["eff"][k] * (n + s["pull"]) / n, s["eff"][k])] + [fair_cost(side, k, s, self.rng)])
        c = 100 * np.array(costs)
        out["cost"] = c.mean(axis=0).tolist()  # true, plain averages, pulled, drawn
        out["cost_miss"] = float(np.abs(c[:, 3] - c[:, 0]).mean())
        who = np.array(sorted({self.at[c] for _, c in seats}))
        se, middle = np.sqrt(np.diag(self.quick[learn, ridge].inv)), power[:-1].mean()
        out["covered_strength"] = float((np.abs(b[who] - (power[who] - middle)) <= WIDER * se[who]).mean())
        return out


def summary(rounds: list[dict]) -> dict:
    """Averages over the made-up seasons, and again over only those that passed, since nothing is shown otherwise."""
    def of(rs: list[dict]) -> dict:
        return {k: np.round(np.mean([r[k] for r in rs], axis=0), 3).tolist() for k in rs[0] if k != "pass"} if rs else {}

    return {"passed": float(np.mean([r["pass"] for r in rounds])), "all": of(rounds), "when passed": of([r for r in rounds if r["pass"]])}


def power_table(rounds: int = 60) -> dict:
    """How often the test would pass on 16,000 + 4,000 games, for true matchup effects with a spread of 0 to 4 points."""
    games, rng = picks(), np.random.default_rng(SEED)
    need = LEARN + CHECK
    if len(games) < need:
        games += [games[i] for i in rng.choice(len(games), need - len(games))]
    sim = Simulation([games[i] for i in rng.permutation(len(games))[:need]], LEARN)
    return {f"{sd} points": summary([sim.once(sd) for _ in range(rounds)]) for sd in (0, 1, 2, 3, 4)}


def main() -> None:
    if sys.argv[1:] == ["power"]:
        print(json.dumps(power_table(), indent=1))
        return
    if sys.argv[1:]:
        raise SystemExit(__doc__)
    if (ROOT / "reports" / "results" / "matchups.json").exists():
        raise SystemExit("This test has already been run: reports/results/matchups.json. It runs once, so the answer can't be picked from several tries.")
    games = ranked()
    if len(games) < LEARN + CHECK:
        raise SystemExit(f"{len(games):,} games are saved; the plan needs {LEARN + CHECK:,}.")
    table, result = run(games)
    (ROOT / "data" / "draft").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "draft" / "matchups.json").write_text(json.dumps(table), encoding="utf-8")
    (ROOT / "reports" / "results" / "matchups.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
