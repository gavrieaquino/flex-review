"""The draft review: which draft checks go with winning, and a draft win chance from champion experience. Plan: docs/plans/draft.md.

Every cut-off below was written down before any result was looked at.

Run:  .venv/Scripts/python.exe -m flexreview.research.draft checks        champion strength and five of the checks, on the collected ranked games
      .venv/Scripts/python.exe -m flexreview.research.draft experience    champion experience and the comfort check, on the drafts with mastery
"""

from __future__ import annotations

import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from flexreview.paths import ROOT
from flexreview.research.mastery_gain import measure, saved

LEARN, CHECK, DRAFTS, SEED = 16000, 4000, 3377, 20261224
WIDE = 2.773  # standard errors for a 95% range shared by nine questions (the six checks and the three in matchups.py and pick_order.py)
OFF_ROLE, KNOWN = 0.05, 50  # a role that holds under 5% of a champion's games, for champions with 50 or more
MIX, SOFT = 0.90, 0.15  # the most one-sided tenth of teams by damage, the lowest 15% by crowd control
PAIR, PULL, WORSE = 50, 200, -0.03  # matchup: games needed, games' worth of doubt, points of win rate below expected
NEW, KNOWN_POINTS, GAME = 10000, 5000, 700  # points under which a champion is barely known, or new, and points one game typically adds
CONTROL = re.compile(r"\b(stun|root(?:s|ed|ing)?\b|snar|knock(?!\w* down)|into the air|airborne|charm|fear(?:s|ed|ing)?\b|flee|terrif|taunt|suppress|asleep|sleep|polymorph|immobiliz|drag|pull)", re.IGNORECASE)
# Passives whose plain text only mentions control (immunity, a name, a knock-up by someone else), and one pull Riot does not tag. Read by hand from the texts.
NOT_CONTROL, ALSO_CONTROL = {"smolder", "drmundo", "graves", "kaisa", "lucian", "neeko", "zyra"}, {"mordekaiser"}
CHECKS = ("comfort", "role", "damage mix", "front line", "crowd control", "lane matchup")


def stops(ability: dict) -> bool:
    """Does it stop someone from moving? Riot's full texts tag each effect; passives only have a plain description."""
    text = " ".join(re.findall(r"<status>(.*?)</status>", ability["tooltip"])) if "tooltip" in ability else ability["description"]
    return bool(CONTROL.search(text))


def champions() -> dict[str, dict]:
    """Riot's own class tags and ability texts: is it a tank, and how many abilities can stop someone."""
    from flexreview.poster import Art

    a = Art()
    f = a.dir / "championFull.json"
    if not f.exists():
        f.write_bytes(a._get(f"{a.BASE}/cdn/{a.version}/data/en_US/championFull.json"))
    data = json.loads(f.read_text(encoding="utf-8"))["data"]
    return {a._key(c["id"]): {"tank": "Tank" in c["tags"], "control": sum(map(stops, c["spells"])) + (stops(c["passive"]) and key_of(c["id"]) not in NOT_CONTROL) + (key_of(c["id"]) in ALSO_CONTROL)} for c in data.values()}


def key_of(name: str) -> str:
    return "".join(c for c in name.lower() if c.isalnum())


def ranked() -> list[dict]:
    """Just the drafts, damage and results of the collected games, oldest first."""
    out = []
    for f in sorted((ROOT / "data" / "ranked").glob("part_*.jsonl.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as lines:
            for t in lines:
                i = json.loads(t)["info"]
                out.append({"date": i["date"], "win": i["win"], "champs": [key_of(c) for c in i["champs"]], "dealt": [d[:3] for d in i["dealt"]]})
    return sorted(out, key=lambda g: g["date"])


def learn_facts(games: list[dict], info: dict[str, dict]) -> dict:
    """What the checks need, from the learning games only. No results are used here except for lane matchups."""
    seat: dict[str, Counter] = defaultdict(Counter)
    dealt: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(3))
    for g in games:
        for i, c in enumerate(g["champs"]):
            seat[c][i % 5] += 1
            dealt[c] += g["dealt"][i]
    f: dict = {"info": info, "seat": {c: {str(k): v for k, v in s.items()} for c, s in seat.items()}, "dealt": {c: (v / len_of(seat[c])).tolist() for c, v in dealt.items()}}
    teams = [t for g in games for t in (g["champs"][:5], g["champs"][5:])]
    f["mix"] = float(np.quantile([one_sided(t, f) for t in teams], MIX))
    counts = np.array([control(t, f) for t in teams])
    f["soft"] = int(min(np.unique(counts), key=lambda n: abs((counts <= n).mean() - SOFT)))  # whole numbers, so take the one closest to 15% of teams
    return f


def len_of(c: Counter) -> int:
    return max(1, sum(c.values()))


def one_sided(team: list[str], f: dict) -> float:
    """The larger of physical and magic damage as a share of the two, going by what these champions usually deal."""
    d = np.sum([f["dealt"].get(c, [0, 0, 0]) for c in team], axis=0)
    return float(max(d[0], d[1]) / max(1, d[0] + d[1]))


def control(team: list[str], f: dict) -> int:
    return sum(f["info"].get(c, {"control": 0})["control"] for c in team)


def off_role(champ: str, seat: int, f: dict) -> bool:
    s = f["seat"].get(champ, {})
    n = sum(s.values())
    return n >= KNOWN and s.get(str(seat), 0) / n < OFF_ROLE


def wrong(team: list[str], f: dict) -> dict[str, bool]:
    """The four checks that need only our own five champions, top to support."""
    return {"role": any(off_role(c, i, f) for i, c in enumerate(team)), "damage mix": one_sided(team, f) > f["mix"], "front line": not any(f["info"].get(c, {"tank": False})["tank"] for c in team),
            "crowd control": control(team, f) <= f["soft"]}


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-z))


def fit(x: np.ndarray, y: np.ndarray, ridge: np.ndarray | float = 1e-6, base: np.ndarray | float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Logistic regression with a penalty per column, on top of `base`, which is taken as given. Returns the weights and their standard errors."""
    b, pen = np.zeros(x.shape[1]), np.eye(x.shape[1]) * ridge
    for _ in range(40):
        p = sigmoid(base + x @ b)
        h = (x * (p * (1 - p))[:, None]).T @ x + pen
        step = np.linalg.solve(h, x.T @ (y - p) - pen @ b)
        b += step
        if np.abs(step).max() < 1e-9:
            break
    return b, np.sqrt(np.diag(np.linalg.inv(h)))


def error(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def better(new: np.ndarray, old: np.ndarray) -> dict:
    """Is the new model's error lower, with its whole 95% range below zero?"""
    d = new - old
    half = 1.96 * d.std(ddof=1) / len(d) ** 0.5
    return {"old": float(old.mean()), "new": float(new.mean()), "difference": float(d.mean()), "low": float(d.mean() - half), "high": float(d.mean() + half), "pass": bool(d.mean() + half < 0)}


def one_hot(games: list[dict], names: list[str]) -> np.ndarray:
    """+1 for each blue champion, -1 for each red one, then the side."""
    at, x = {c: i for i, c in enumerate(names)}, np.zeros((len(games), len(names) + 1))
    x[:, -1] = 1
    for r, g in enumerate(games):
        for i, c in enumerate(g["champs"]):
            if c in at:
                x[r, at[c]] += 1 if i < 5 else -1
    return x


def strength(old: list[dict], new: list[dict]) -> tuple[dict, dict[str, float]]:
    """Do champion win rates predict the newest games better than side alone? The penalty is chosen inside the older games."""
    names = sorted({c for g in old for c in g["champs"]})
    x, y = one_hot(old, names), np.array([g["win"] for g in old], dtype=float)
    cut = len(old) * 7 // 8

    def weights(ridge: float, upto: int) -> np.ndarray:
        pen = np.full(x.shape[1], ridge)
        pen[-1] = 1e-6
        return fit(x[:upto], y[:upto], pen)[0]

    ridge = min((30, 100, 300, 1000, 3000), key=lambda r: error(sigmoid(x[cut:] @ weights(r, cut)), y[cut:]).mean())
    b = weights(ridge, len(old))
    z, w = one_hot(new, names), np.array([g["win"] for g in new], dtype=float)
    side = np.full(len(new), y.mean())
    return {**better(error(sigmoid(z @ b), w), error(side, w)), "penalty": ridge, "games": len(new)}, dict(zip(names, b[:-1].tolist()))


def matchups(games: list[dict], power: dict[str, float], side: float) -> dict[str, float]:
    """Lane pairs with 50 or more games: how far the first one falls from what both champions' strength says, pulled towards zero."""
    got: dict[str, list] = defaultdict(list)
    for g in games:
        p = float(sigmoid(np.array(side + sum(power.get(c, 0) * (1 if i < 5 else -1) for i, c in enumerate(g["champs"])))))
        for i in range(5):
            a, b = g["champs"][i], g["champs"][i + 5]
            if a != b:
                got[f"{i}|{a}|{b}"].append(g["win"] - p)
                got[f"{i}|{b}|{a}"].append(p - g["win"])
    return {k: float(sum(v) / (len(v) + PULL)) for k, v in got.items() if len(v) >= PAIR}


def effect(flag: np.ndarray, y: np.ndarray) -> dict:
    """What a wrong mark goes with. `flag` is blue's mark minus red's. In points of win chance from an even game, range widened for the number of questions."""
    if (flag != 0).sum() < 30:
        return {"teams": int((flag != 0).sum()), "points": 0.0, "low": -99.0, "high": 99.0}
    b, se = fit(np.column_stack([flag, np.ones(len(flag))]), y)
    pts = [100 * float(sigmoid(np.array(v)) - 0.5) for v in (b[0], b[0] - WIDE * se[0], b[0] + WIDE * se[0])]
    return {"teams": int((flag != 0).sum()), "points": pts[0], "low": pts[1], "high": pts[2]}


def run_checks(games: list[dict], info: dict[str, dict]) -> dict:
    """Champion strength and five checks. A check passes if it clearly goes with losing in the older games and the newest agree, at half the size or more."""
    old, new = games[:-CHECK], games[-CHECK:]
    f, y = learn_facts(old, info), [np.array([g["win"] for g in part], dtype=float) for part in (old, new)]
    champ, power = strength(old, new)
    out: dict = {"games": [len(old), len(new)], "strength": champ, "checks": {}}
    marks = [[(wrong(g["champs"][:5], f), wrong(g["champs"][5:], f)) for g in part] for part in (old, new)]
    for k in ("role", "damage mix", "front line", "crowd control"):
        a, b = (effect(np.array([float(u[k]) - float(t[k]) for u, t in m]), v) for m, v in zip(marks, y))
        out["checks"][k] = {"older": a, "newest": b, "pass": a["high"] < 0 and b["points"] <= a["points"] / 2}
    side = float(np.log(y[0].mean() / (1 - y[0].mean())))
    f["pairs"] = matchups(old, power, side)
    b = effect(np.array([sum((f["pairs"].get(f"{i}|{g['champs'][i]}|{g['champs'][i + 5]}", 0) < WORSE) * 1.0 - (f["pairs"].get(f"{i}|{g['champs'][i + 5]}|{g['champs'][i]}", 0) < WORSE) for i in range(5)) for g in new]), y[1])
    out["checks"]["lane matchup"] = {"newest": b, "pairs": len(f["pairs"]), "pass": b["high"] < 0}  # it was built from the older games' results
    return {"result": out, "facts": {**f, "power": power if champ["pass"] else {}}}


# ---------- champion experience

def collected() -> list[dict]:
    """The drafts saved with everyone's mastery."""
    return [json.loads(t) for f in sorted((ROOT / "data" / "draft").glob("part_*.jsonl.gz")) for t in gzip.decompress(f.read_bytes()).decode().split("\n")]


def before_game(points: float, off: float = GAME) -> float:
    return max(0.0, points - off)


def experience(points: list[float], off: float = GAME) -> tuple[float, float]:
    """A team's average and its least experienced player, on a log scale."""
    v = np.log10(1000 + np.array([before_game(p, off) for p in points]))
    return float(v.mean()), float(v.min())


def taken_off(d: dict, off: tuple[float, float]) -> tuple[float, float]:
    """The points this game added for a blue and a red player. `off` is what a win and a loss give."""
    return off if d["win"] else (off[1], off[0])


def rows(drafts: list[dict], off: tuple[float, float] = (GAME, GAME)) -> np.ndarray:
    """Side, account level, average experience, lowest experience: blue minus red."""
    out = []
    for d in drafts:
        pts, lvl, (blue, red) = [p[0] for p in d["players"]], np.log([max(1, p[1]) for p in d["players"]]), taken_off(d, off)
        a, b = experience(pts[:5], blue), experience(pts[5:], red)
        out.append([1.0, lvl[:5].mean() - lvl[5:].mean(), a[0] - b[0], a[1] - b[1]])
    return np.array(out)


def five_blocks(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Each fifth, by date, predicted from the other four."""
    block, p = np.arange(len(y)) * 5 // len(y), np.zeros(len(y))
    for k in range(5):
        p[block == k] = sigmoid(x[block == k] @ fit(x[block != k], y[block != k], 1.0)[0])
    return p


def judge_experience(drafts: list[dict], off: tuple[float, float]) -> tuple[dict, np.ndarray, np.ndarray]:
    """Experience against side and account level, whether it holds without new players, and the comfort check, with `off` taken off for a win and a loss."""
    x, y = rows(drafts, off), np.array([d["win"] for d in drafts], dtype=float)
    p, b = five_blocks(x, y), fit(x, y, 1.0)[0]
    out = {**better(error(p, y), error(five_blocks(x[:, :2], y), y)), "games": len(drafts), "right": float(((p > 0.5) == y).mean())}
    before = np.array([[before_game(q[0], taken_off(d, off)[i // 5]) for i, q in enumerate(d["players"])] for d in drafts])
    # Without anyone new, the same experience gap must go with at least half as much: 1 is the same effect, 0 is none.
    known, score = before.min(axis=1) >= KNOWN_POINTS, x[:, 2:] @ b[2:]
    kept = float(fit(np.column_stack([x[known, :2], score[known]]), y[known])[0][-1]) if known.sum() >= 200 else 0.0
    new = (before < NEW).astype(float)
    comfort = effect(new[:, :5].max(axis=1) - new[:, 5:].max(axis=1), y)
    return {**out, "games without new players": int(known.sum()), "effect kept without new players": kept, "comfort": {**comfort, "pass": comfort["high"] < 0}, "holds": out["pass"] and kept >= 0.5}, p, y


def run_experience(drafts: list[dict], gain: dict, power: dict[str, float] | None = None) -> dict:
    """Does champion experience beat side and account level, and does champion strength (`power`, if it passed) add to that?

    Points are read after the game, and a win may give more of them. So what a win and a loss gave our own players (`gain`) is taken off first. Everything must
    also pass with the largest difference those numbers allow, which leans against finding an effect."""
    drafts = sorted(drafts, key=lambda d: d["date"])
    off, middle = (gain["win"], gain["loss"]), (gain["win"] + gain["loss"]) / 2
    wide = max(gain["gap_high"], 0.0)
    main_, p, y = judge_experience(drafts, off)
    strict, *_ = judge_experience(drafts, (middle + wide / 2, max(0.0, middle - wide / 2)))
    groups, luck = np.array_split(np.argsort(p), 10), np.random.default_rng(SEED)

    def gap(won: np.ndarray) -> float:
        return float(100 * np.mean([abs(p[g].mean() - won[g].mean()) for g in groups]))

    stronger = None
    if power:
        s = np.array([[sum(power.get(key_of(c), 0) * (1 if i < 5 else -1) for i, c in enumerate(d["champs"]))] for d in drafts])
        stronger = better(error(five_blocks(np.hstack([rows(drafts, off), s]), y), y), error(p, y))
    miss, (typical, most) = gap(y), np.quantile([gap(luck.random(len(p)) < p) for _ in range(1000)], [0.5, 0.95]).tolist()
    return {"gain": gain, "experience": main_, "with the largest win bonus": strict, "strength added": stronger, "gap": miss, "gap a perfect model would show": [typical, most], "honest": miss <= most,
            "comfort passes": main_["comfort"]["pass"] and strict["comfort"]["pass"], "pass": main_["holds"] and strict["holds"] and miss <= most, "weights": fit(rows(drafts, off), y, 1.0)[0].tolist()}


def main() -> None:
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    out: Path = ROOT / "reports" / "results" / f"draft_{what}.json"
    if out.exists():
        raise SystemExit(f"This test has already been run: {out}. It runs once, so the answer can't be picked from several tries.")
    if what == "checks":
        games = ranked()
        if len(games) < LEARN + CHECK:
            raise SystemExit(f"{len(games):,} games are saved; the plan needs {LEARN + CHECK:,}.")
        r = run_checks(games, champions())
        (ROOT / "data" / "draft").mkdir(parents=True, exist_ok=True)
        (ROOT / "data" / "draft" / "facts.json").write_text(json.dumps(r["facts"]), encoding="utf-8")
        out.write_text(json.dumps(r["result"], indent=1), encoding="utf-8")
        print(json.dumps(r["result"], indent=1))
    elif what == "experience":
        drafts = collected()
        if len(drafts) < DRAFTS:
            raise SystemExit(f"{len(drafts):,} drafts are saved; the plan needs {DRAFTS:,}.")
        gain = measure(saved())
        if not gain:
            raise SystemExit("Not enough of our own games yet to know what a win and a loss add. See python -m flexreview.research.mastery_gain show")
        facts = ROOT / "data" / "draft" / "facts.json"
        r = run_experience(drafts, gain, json.loads(facts.read_text(encoding="utf-8"))["power"] if facts.exists() else None)
        out.write_text(json.dumps(r, indent=1), encoding="utf-8")
        print(json.dumps(r, indent=1))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
