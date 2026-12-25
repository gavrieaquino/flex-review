"""General item rules: does one kind of item go with a better next five minutes than the usual alternative? Plan: docs/plans/items.md.

Each rule compares two options for the same kind of buy, in the same situation. The measure is how the win chance moves from just before the
buy to five minutes later. Associations, not causes. For review after a game only, and always shown as options.

Run:  .venv/Scripts/python.exe -m flexreview.research.items power      how often each option is bought and the smallest effect each rule could detect. Drops the results on reading
      .venv/Scripts/python.exe -m flexreview.research.items test       the real run. Needs the frozen rule list and 20,000 games, and runs once
"""

from __future__ import annotations

import bisect
import gzip
import json
import re
import sys
from collections import defaultdict
from collections.abc import Callable, Iterator
from statistics import NormalDist

import numpy as np

from flexreview.paths import ROOT
from flexreview.research.coach import FIRST_MINUTE, calibration, even, fit_simple, moments, sigmoid, simple_inputs
from flexreview.research.draft import key_of

FROZEN = True  # the owner approved the rule list in the plan on 2026-12-24
RAW, RESULT = ROOT / "data" / "ranked", ROOT / "reports" / "results" / "items_result.json"
LEARN, CHECK, SEED = 16000, 4000, 20261224
WINDOW, VISIT = 300, 30  # seconds after the buy; buys this close together are one shop visit
FINISHED, PART = 2000, (700, 1300)  # gold: a finished item, and a mid-sized part
TOP = 0.75  # one-sided damage and heavy healing: the top quarter of teams
WALL = 150  # armour from items, added up over the five enemies
AHEAD = 1000  # gold over the lane opponent
FOLDS, HONEST = 5, 2.0  # parts for cross-fitting; how far the win-chance model may be off, in points
MINUTES, GOLD, CHANCE = (10, 15, 20, 25, 30), (-2000, -1000, 0, 1000, 2000), (0.2, 0.4, 0.6, 0.8)  # edges of the bands that buys are matched on
RULES = {
    "armour": ("Armour into a mostly physical team", "a finished armour item", "a finished health or magic resistance item"),
    "magic resistance": ("Magic resistance into a mostly magic team", "a finished magic resistance item", "a finished health or armour item"),
    "boots": ("Resistance boots into a one-sided team", "boots with the matching resistance", "any other finished boots"),
    "anti-heal": ("Anti-heal into heavy healing", "the team's first anti-heal item", "another part at a similar price"),
    "armour penetration": ("Armour penetration into armour", "a finished item with % armour penetration", "another finished attack damage item"),
    "ahead": ("A defensive item for a carry who is ahead", "a finished item with armour or magic resistance", "a finished item with neither"),
    "boots first": ("Finishing boots before the first item", "finished boots", "a part at a similar price"),
    "control ward": ("Control wards for supports", "a shop visit with a control ward", "a shop visit without one"),
}
WIDE = NormalDist().inv_cdf(1 - 0.025 / len(RULES))  # standard errors for a 95% range shared by all the rules


# ---------- what the items and champions are, from Riot's files

def describe_item(x: dict) -> dict:
    """The few facts the rules need, from Data Dragon's stats, tags, price and text."""
    s, text, tags = x.get("stats", {}), x.get("description", ""), x.get("tags", [])
    price, boots = x["gold"]["total"], "Boots" in tags
    pen = bool(re.search(r"\d+%</attention> Armor Penetration", text))
    return {"armour": s.get("FlatArmorMod", 0), "mr": s.get("FlatSpellBlockMod", 0), "health": s.get("FlatHPPoolMod", 0), "ad": s.get("FlatPhysicalDamageMod", 0),
            "price": price, "from": [int(i) for i in x.get("from", [])], "wounds": "Wounds" in text, "pen": pen,
            "shred": "ArmorPenetration" in tags and "Lethality" not in text and not pen, "boots": boots, "finished": price >= FINISHED and not boots,
            "good boots": boots and x.get("depth", 1) == 2, "part": PART[0] <= price <= PART[1] and not boots and "Consumable" not in tags and x.get("depth", 1) <= 2, "ward": x["name"] == "Control Ward"}


def catalogue(patches: list[str]) -> dict[str, dict[int, dict]]:
    """Item facts for each patch, saved next to the other Data Dragon files."""
    from flexreview.poster import Art

    folder, out = ROOT / "data" / "ddragon", {}
    for p in patches:
        f = folder / f"item_{p}.json"
        if not f.exists():
            version = next(v for v in json.loads(Art._get(f"{Art.BASE}/api/versions.json")) if v.startswith(p + "."))
            f.write_bytes(Art._get(f"{Art.BASE}/cdn/{version}/data/en_US/item.json"))
        out[p] = {int(k): describe_item(x) for k, x in json.loads(f.read_text(encoding="utf-8"))["data"].items()}
    return out


def classes() -> dict[str, str]:
    """Riot's first class tag for each champion."""
    from flexreview.poster import Art

    d = json.loads((Art().dir / "champion.json").read_text(encoding="utf-8"))["data"]
    return {key_of(c["id"]): c["tags"][0] for c in d.values()}


# ---------- what each player held and bought

def tidy(rows: list[list]) -> list[tuple[int, str, int]]:
    """One player's buys and sales without the ones they undid."""
    acts: list[tuple[int, str, int]] = []
    for sec, _, what, item, after in rows:
        if what in "BS":
            acts.append((sec, what, item))
        elif what == "U":
            gone = ("B", item) if item else ("S", after)
            at = next((i for i in range(len(acts) - 1, -1, -1) if acts[i][1:] == gone), None)
            if at is not None:
                acts.pop(at)
    return acts


def build(held: list[int], item: int, facts: dict[int, dict]) -> None:
    """Buying an item uses up the parts of it that are held, and parts of parts."""
    for part in facts[item]["from"] if item in facts else []:
        if part in held:
            held.remove(part)
        else:
            build(held, part, facts)


class Bag:
    """What a player held after each buy or sale."""

    def __init__(self, rows: list[list], facts: dict[int, dict]) -> None:
        self.acts = [a for a in tidy(rows) if a[2] in facts]
        self.times, self.held = [], [[]]
        now: list[int] = []
        for sec, what, item in self.acts:
            now = list(now)
            if what == "B":
                build(now, item, facts)
                now.append(item)
            elif item in now:
                now.remove(item)
            self.times.append(sec)
            self.held.append(now)

    def before(self, sec: float) -> list[int]:
        return self.held[bisect.bisect_left(self.times, sec)]

    def visits(self) -> list[tuple[int, list[int]]]:
        """(second of the first buy, items bought) for each trip to the shop."""
        out: list[tuple[int, list[int]]] = []
        last = -1e9
        for sec, what, item in self.acts:
            if what == "B":
                if sec - last > VISIT:
                    out.append((sec, []))
                out[-1][1].append(item)
                last = sec
        return out


# ---------- the rules

def learn_facts(games: list[dict], kind: dict[str, str]) -> dict:
    """Usual damage and healing for each champion, and the cut-offs for one-sided teams. From the learning games only, and no results are used."""
    total: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(4))
    for g in games:
        for c, d in zip(g["champs"], g["dealt"]):
            total[c] += [d[0], d[1], d[3] / g["minutes"], 1]
    f: dict = {"kind": kind, "usual": {c: (v[:3] / v[3]).tolist() for c, v in total.items()}}
    teams = [team_facts(t, f) for g in games for t in (g["champs"][:5], g["champs"][5:])]
    physical, healing = np.array(teams).T
    f["physical"], f["magic"], f["healing"] = float(np.quantile(physical, TOP)), float(np.quantile(physical, 1 - TOP)), float(np.quantile(healing, TOP))
    return f


def team_facts(team: list[str], f: dict) -> tuple[float, float]:
    """(physical share of physical and magic damage, healing a minute) that these champions usually have."""
    d = np.sum([f["usual"].get(c, [1, 1, 0]) for c in team], axis=0)
    return float(d[0] / max(1, d[0] + d[1])), float(d[2])


def options(role: int, champ: str, new: list[dict], held: list[dict], enemy: tuple[float, float], wall: float, healed: bool, lead: float, sec: float, f: dict) -> Iterator[tuple[str, bool, bool]]:
    """(rule, chose the first option, the situation holds) for one shop visit. Everything here is known when the shop opens."""
    kind, usual = f["kind"].get(champ, ""), f["usual"].get(champ, [1, 1, 0])
    physical, magic = enemy[0] >= f["physical"], enemy[0] <= f["magic"]
    done, had = [x for x in new if x["finished"]], sum(x["finished"] for x in held)
    if len(done) == 1:
        x = done[0]
        tough = x["armour"] or x["mr"]
        if kind in ("Tank", "Fighter") and bool(x["armour"]) + bool(x["mr"]) < 2 and (tough or x["health"]):
            yield "armour", bool(x["armour"]), physical
            yield "magic resistance", bool(x["mr"]), magic
        if had and kind != "Tank" and usual[0] >= 0.6 * (usual[0] + usual[1]) and x["ad"] and not x["shred"]:
            yield "armour penetration", x["pen"], wall >= WALL
        if had and role != 4 and kind in ("Marksman", "Mage", "Assassin") and lead >= AHEAD:
            yield "ahead", bool(tough), True
    boots = [x for x in new if x["good boots"]]
    shod = any(x["good boots"] for x in held)
    if boots and not shod and (physical or magic):
        yield "boots", bool(boots[0]["armour"] if physical else boots[0]["mr"]), True
    if not done:
        parts = any(x["part"] for x in new)
        wounds = any(x["wounds"] for x in new)
        if not healed and (wounds or parts):
            yield "anti-heal", wounds, enemy[1] >= f["healing"]
        if not had and sec < 900 and (boots or parts) and any(x["boots"] for x in held) and not shod:
            yield "boots first", bool(boots), True
    if role == 4 and sec >= 600 and any(x["price"] >= 250 for x in new):
        yield "control ward", any(x["ward"] for x in new), True


def decisions(g: dict, items: dict[int, dict], f: dict) -> list[tuple]:
    """(rule, first option, situation holds, player 0-9, second, own gold, gold lead over the opponent in the role, finished items) for every buy a rule covers."""
    champs = [key_of(c) for c in g["info"]["champs"]]
    rows: list[list] = [[] for _ in range(10)]
    for b in g["buys"]:
        rows[b[1] - 1].append(b)
    bags = [Bag(r, items) for r in rows]
    enemy = [team_facts(champs[5:], f), team_facts(champs[:5], f)]
    end, out = 60 * g["info"]["minutes"], []
    for i, bag in enumerate(bags):
        us, them = (0, 5) if i < 5 else (5, 0)
        for sec, bought in bag.visits():
            if not 60 * FIRST_MINUTE < sec < end:
                continue
            frame = g["frames"][min(int(sec // 60), len(g["frames"]) - 1)]
            if not frame[i] or not frame[(i + 5) % 10]:
                continue
            wall = sum(items[x]["armour"] for j in range(them, them + 5) for x in bags[j].before(sec))
            healed = any(items[x]["wounds"] for j in range(us, us + 5) for x in bags[j].before(sec))
            held, gold, lead = [items[x] for x in bag.before(sec)], frame[i][2], frame[i][2] - frame[(i + 5) % 10][2]
            for rule, first, inside in options(i % 5, champs[i], [items[x] for x in bought], held, enemy[i // 5], wall, healed, lead, sec, f):
                out.append((rule, first, inside, i, sec, gold, lead, sum(x["finished"] for x in held)))
    return out


# ---------- from games to numbers

def small(x: np.ndarray) -> np.ndarray:
    """What the win-chance model sees, with the clock kept apart so it takes half the room."""
    z = simple_inputs(x)
    return np.column_stack([z[:, :13], x[:, -2]]).astype(np.float32)


def logit(z: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Log-odds for blue from the saved numbers."""
    return z[:, :13] @ weights[:13] + (z[:, :13] * (z[:, 13:] - 0.7)) @ weights[13:26] + weights[26]


def gather(games: Iterator[tuple[int, dict]], items: dict[str, dict[int, dict]], f: dict, learn: bool) -> dict:
    """Every buy the rules cover, with the position five minutes earlier, just before it and five minutes later (or at the end, if that comes first).
    With `learn`, also a random moment in each minute for the win-chance model."""
    names = {c: i for i, c in enumerate(sorted(f["kind"]))}
    rules = list(RULES)
    out: dict[str, list] = defaultdict(list)
    rng, at = np.random.default_rng(SEED), 0
    for n, g in games:
        end = 60 * g["info"]["minutes"]
        ds = decisions(g, items[g["info"]["patch"]], f)
        shop = sorted({d[4] for d in ds})
        m = np.arange(FIRST_MINUTE, len(g["frames"]) - 1) if learn else np.arange(0)
        asked = [*(max(60 * FIRST_MINUTE, s - WINDOW) for s in shop), *shop, *(min(s + WINDOW, end) for s in shop), end, *np.minimum(60 * (m + rng.random(len(m))), end)]
        times = sorted(set(asked))
        x, where = moments(g, times), {t: i for i, t in enumerate(times)}
        rows = [where[t] for t in asked]
        k = len(shop)
        z = small(x[rows[:3 * k + 1]])
        out["ends"].append(z[-1:])
        out["game"].append(n)
        if ds:
            for name, part in zip(("early", "before", "after"), np.split(z[:-1], 3)):
                out[name].append(part)
            visit = {s: at + i for i, s in enumerate(shop)}
            champs = [names.get(key_of(c), -1) for c in g["info"]["champs"]]
            out["buys"].append(np.array([(rules.index(r), first, inside, i, s, gold, lead, had, visit[s], n, champs[i], s + WINDOW >= end) for r, first, inside, i, s, gold, lead, had in ds], dtype=np.int32))
            at += k
        if learn:
            out["learn"].append(x[rows[3 * k + 1:]])
            out["of"].append(np.full(len(m), n))
    return {k: np.array(v) if k == "game" else np.concatenate(v) for k, v in out.items()}


def scored(t: dict, chance_of: Callable[[np.ndarray, np.ndarray], np.ndarray], result: dict[int, bool]) -> dict[str, np.ndarray]:
    """The win chance around each buy from the buyer's side. A game that ends inside the window counts with its result, never dropped."""
    b = t["buys"]
    red, game = b[:, 3] >= 5, b[:, 9]
    early, before, after = (chance_of(t[k][b[:, 8]], game) for k in ("early", "before", "after"))
    over = b[:, 11] == 1
    after = np.where(over, np.array([float(result[n]) if o else 0.0 for n, o in zip(game.tolist(), over.tolist())]), after)
    early, before, after = (np.where(red, 1 - v, v) for v in (early, before, after))
    return {"move": 100 * (after - before), "before": before, "trend": before - early}


# ---------- the comparison

def level(v: np.ndarray, groups: list[np.ndarray]) -> np.ndarray:
    """Take the average of every group out of each column, going round until all kinds of group are level at once."""
    v = v.copy()
    for _ in range(200):
        worst = 0.0
        for g in groups:
            mean = np.column_stack([np.bincount(g, c) for c in v.T]) / np.maximum(1, np.bincount(g))[:, None]
            v -= mean[g]
            worst = max(worst, float(np.abs(mean).max()))
        if worst < 1e-6:
            break
    return v


def compare(b: np.ndarray, s: dict[str, np.ndarray]) -> dict:
    """First option minus second, in points of win chance over the next five minutes. Matched on role, minute, gold lead and win chance, and on the champion;
    what is left inside a band is adjusted for. The error is counted by game, because buys in one game share its luck."""
    first = b[:, 1] == 1
    cell = np.ravel_multi_index((b[:, 3] % 5, np.digitize(b[:, 4] / 60, MINUTES), np.digitize(b[:, 6], GOLD), np.digitize(s["before"], CHANCE)), (5, 6, 6, 5))
    both = (np.bincount(cell[first], minlength=900) > 0) & (np.bincount(cell[~first], minlength=900) > 0)
    use = both[cell]
    out = {"first": int((first & use).sum()), "second": int((~first & use).sum()), "unmatched": float(1 - use.mean()) if len(use) else 1.0, "points": 0.0, "error": float("inf")}
    if min(out["first"], out["second"]) < 100:
        return out
    b, cell, p = b[use], cell[use], np.clip(s["before"][use], 0.01, 0.99)
    v = np.column_stack([s["move"][use], first[use], np.log(p / (1 - p)), s["trend"][use], b[:, 4] / 600, b[:, 5] / 1000, b[:, 6] / 1000, b[:, 7]]).astype(np.float64)
    v = level(v, [np.unique(cell, return_inverse=True)[1], np.unique(b[:, 10], return_inverse=True)[1]])
    rest = v[:, 2:]
    pick = v[:, 1] - rest @ np.linalg.lstsq(rest, v[:, 1], rcond=None)[0]
    move = v[:, 0] - rest @ np.linalg.lstsq(rest, v[:, 0], rcond=None)[0]
    size = float(pick @ pick)
    points = float(pick @ move) / size
    by_game = np.bincount(np.unique(b[:, 9], return_inverse=True)[1], pick * (move - points * pick))
    return {**out, "points": points, "error": float(np.sqrt((by_game**2).sum() * len(by_game) / (len(by_game) - 1)) / size)}


def ranged(r: dict) -> dict:
    return {**r, "low": r["points"] - WIDE * r["error"], "high": r["points"] + WIDE * r["error"]}


def verdict(old: dict, new: dict, honest: bool) -> dict:
    """Passes if the older range leaves out zero and the newest games agree in sign at half the size or more. The sign says which option went better."""
    clear = old["low"] > 0 or old["high"] < 0
    agrees = old["points"] * new["points"] > 0 and abs(new["points"]) >= abs(old["points"]) / 2
    return {"pass": bool(honest and clear and agrees), "better": "first" if old["points"] > 0 else "second"}


def pick(t: dict, s: dict[str, np.ndarray], rule: int, inside: bool, among: np.ndarray) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    b = t["buys"]
    use = (b[:, 0] == rule) & (b[:, 2] == inside) & among
    return b[use], {k: v[use] for k, v in s.items()}


# ---------- the whole run

def drafts(source: Callable[[], Iterator[dict]]) -> list[dict]:
    """Date, champions, damage and length of every usable game, in the order read. No results."""
    out = []
    for n, g in enumerate(source()):
        i = g["info"]
        if "kill_gold" in g and len(g["frames"]) > FIRST_MINUTE + 1:
            out.append({"n": n, "date": i["date"], "champs": [key_of(c) for c in i["champs"]], "dealt": i["dealt"], "minutes": i["minutes"]})
    return sorted(out, key=lambda d: d["date"])


def run(source: Callable[[], Iterator[dict]], items: dict[str, dict[int, dict]], kind: dict[str, str], learn: int = LEARN, check: int = CHECK) -> dict:
    """The oldest games teach the win-chance model and give the first range; the newest check it. `source` starts again from the first game each time it is called."""
    ds = drafts(source)
    if len(ds) < learn + check:
        raise SystemExit(f"{len(ds):,} games are ready; the plan needs {learn + check:,}.")
    ds = ds[-(learn + check):]
    f = learn_facts(ds[:learn], kind)
    place, result = {d["n"]: i for i, d in enumerate(ds)}, {}
    del ds

    def part(old: bool) -> Iterator[tuple[int, dict]]:
        for n, g in enumerate(source()):
            if n in place and (place[n] < learn) == old:
                result[place[n]] = bool(g["info"]["win"])
                yield place[n], g

    t = gather(part(True), items, f, learn=True)
    x, of = t.pop("learn"), t.pop("of")
    won = np.array([result[i] for i in range(learn)], dtype=float)[of]
    # Each fifth of the older games is judged by a model that saw only the other four, so no game judges itself
    models = np.array([fit_simple(x[of % FOLDS != k], won[of % FOLDS != k], even(of[of % FOLDS != k])) for k in range(FOLDS)])
    z = small(x)
    p = np.empty(len(z))
    for k in range(FOLDS):
        p[of % FOLDS == k] = sigmoid(logit(z[of % FOLDS == k], models[k]))
    miss = calibration(p, won, even(of))
    everything = fit_simple(x, won, even(of))
    del x, z

    def by_fold(z: np.ndarray, game: np.ndarray) -> np.ndarray:
        return sigmoid(np.choose(game % FOLDS, [logit(z, m) for m in models]))

    s = scored(t, by_fold, result)
    t2 = gather(part(False), items, f, learn=False)
    s2 = scored(t2, lambda z, _: sigmoid(logit(z, everything)), result)
    out: dict = {"games": [learn, check], "model off by": miss, "cut-offs": {k: f[k] for k in ("physical", "magic", "healing")}, "rules": {}}
    for r, name in enumerate(RULES):
        old, new = (ranged(compare(*pick(a, b, r, True, np.ones(len(a["buys"]), bool)))) for a, b in ((t, s), (t2, s2)))
        out["rules"][name] = {"older": old, "newest": new, **verdict(old, new, miss <= HONEST), "same choice elsewhere": ranged(compare(*pick(t, s, r, False, np.ones(len(t["buys"]), bool))))}
    return out


# ---------- before the real run: counts and power, without results

def chance_to_pass(effect: float, old: float, new: float) -> float:
    """How often a true effect of this size passes, given the standard errors in the older and newest games."""
    x = effect + old * np.linspace(-8, 8, 4001)
    density = np.exp(-0.5 * ((x - effect) / old) ** 2) / (old * np.sqrt(2 * np.pi))
    agree = np.array([1 - NormalDist(effect, new).cdf(v / 2) for v in x])
    return float((density * agree * (x > WIDE * old)).sum() * (x[1] - x[0]))


def detectable(old: float, new: float) -> float:
    """The smallest true effect that passes 80% of the time."""
    lo, hi = 0.0, 40 * old
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if chance_to_pass(mid, old, new) >= 0.8 else (mid, hi)
    return hi


def power(source: Callable[[], Iterator[dict]], items: dict[str, dict[int, dict]], kind: dict[str, str], weights: np.ndarray) -> dict:
    """Counts, and the detectable effect for each rule. Real effects stay hidden: every game's moves get a random sign first, which removes any effect but keeps
    the noise. The win chance comes from pro games, and a game that ends inside the window gets a coin flip at its last win chance, not its result."""
    ds = drafts(source)
    f, wanted = learn_facts(ds, kind), {d["n"] for d in ds}
    t = gather(((n, g) for n, g in enumerate(source()) if n in wanted), items, f, learn=False)
    rng = np.random.default_rng(SEED)
    ends = sigmoid(logit(t["ends"], weights))
    s = scored(t, lambda z, _: sigmoid(logit(z, weights)), dict(zip(t["game"].tolist(), (rng.random(len(ends)) < ends).tolist())))
    sign = rng.choice([-1.0, 1.0], max(t["game"]) + 1)
    s["move"] = s["move"] * sign[t["buys"][:, 9]]
    out: dict = {"games": len(ds), "cut-offs": {k: f[k] for k in ("physical", "magic", "healing")}, "rules": {}}
    scale = LEARN / len(ds)
    for r, name in enumerate(RULES):
        b, v = pick(t, s, r, True, np.ones(len(t["buys"]), bool))
        c = compare(b, v)
        old = c["error"] / scale**0.5
        out["rules"][name] = {"first": round(c["first"] * scale), "second": round(c["second"] * scale), "unmatched": round(c["unmatched"], 3), "ended inside": round(float(b[:, 11].mean()), 3),
                              "error": round(old, 3), "detectable": round(detectable(old, old * (LEARN / CHECK) ** 0.5), 2)}
    return out


def pro_weights() -> np.ndarray:
    """The win-chance formula from pro games in the coach's order of inputs. A stand-in for planning only."""
    m = json.loads((ROOT / "reports" / "results" / "pro_benchmarks.json").read_text(encoding="utf-8"))["model"]
    w = np.zeros(27)
    w[[0, 1, 2, 3, 6, 8, 11]] = m
    return w


def saved(results: bool) -> Callable[[], Iterator[dict]]:
    """Reads the collected games one at a time. Without `results`, who won is dropped before anything else sees the game."""
    files = sorted(RAW.glob("part_*.jsonl.gz"))  # listed once, so files that arrive during a run don't shift the numbering

    def read() -> Iterator[dict]:
        for f in files:
            with gzip.open(f, "rt", encoding="utf-8") as lines:
                for text in lines:
                    g = json.loads(text)
                    if not results:
                        g["info"].pop("win")
                    yield g
    return read


def main() -> None:
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what not in ("power", "test"):
        print(__doc__)
        return
    if what == "test" and RESULT.exists():
        raise SystemExit("The real run has already been done. It runs once.")
    if what == "test" and not FROZEN:
        raise SystemExit("The rule list is not frozen yet. The owner approves it in docs/plans/items.md first.")
    source = saved(results=what == "test")
    patches = sorted({g["info"]["patch"] for g in saved(results=False)()})
    if what == "power":
        print(json.dumps(power(source, catalogue(patches), classes(), pro_weights()), indent=1))
        return
    r = run(source, catalogue(patches), classes())
    RESULT.write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
