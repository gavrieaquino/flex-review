"""The draft room: the numbers behind the draft win chance and the pick and ban suggestions. Plan: docs/plans/draft.md.

A win chance here is champion strength, plus the draft checks if they add to it, plus our own mastery once that passed. It is learned from ranked games near the stack's rank.

Run:  .venv/Scripts/python.exe -m flexreview.research.draft_room test     do the checks add to champion strength, and is the percentage honest? (run, failed)
      .venv/Scripts/python.exe -m flexreview.research.draft_room again    the second try, with smaller gaps, on the newest games (runs once)
      .venv/Scripts/python.exe -m flexreview.research.draft_room mastery  is the percentage still honest with our own mastery in it? (runs once)
      .venv/Scripts/python.exe -m flexreview.research.draft_room build    fit the numbers the page uses on all collected games
"""

from __future__ import annotations

import json
import sys
from collections import Counter

import numpy as np

from flexreview.paths import ROOT
from flexreview.research.draft import CHECK, KNOWN, OFF_ROLE, SEED, before_game, better, champions, collected, error, fit, key_of, learn_facts, one_hot, one_sided, ranked, sigmoid, taken_off, wrong
from flexreview.research.mastery_gain import measure, saved

CHECKS = ("role", "damage mix", "front line")  # the ones that passed in reports/results/draft_checks.json
PENALTY = 100  # chosen inside the older games by draft.strength
RESULT, SECOND, NUMBERS = ROOT / "reports" / "results" / "draft_room.json", ROOT / "reports" / "results" / "draft_room_2.json", ROOT / "data" / "draft" / "room.json"
THIRD = ROOT / "reports" / "results" / "draft_room_mastery.json"


def table(games: list[dict], names: list[str], facts: dict, checks: tuple[str, ...]) -> np.ndarray:
    """Champions (blue plus, red minus), then the checks (blue minus red), then the side."""
    x = one_hot(games, names)
    if not checks:
        return x
    marks = [(wrong(g["champs"][:5], facts), wrong(g["champs"][5:], facts)) for g in games]
    return np.column_stack([x[:, :-1], [[float(a[k]) - float(b[k]) for k in checks] for a, b in marks], x[:, -1]])


def weights(games: list[dict], names: list[str], facts: dict, checks: tuple[str, ...]) -> tuple[np.ndarray, np.ndarray]:
    x = table(games, names, facts, checks)
    pen = np.full(x.shape[1], 1e-6)
    pen[: len(names)] = PENALTY
    return fit(x, np.array([g["win"] for g in games], dtype=float), pen)


def honesty(p: np.ndarray, y: np.ndarray) -> dict:
    """Ten groups by predicted chance: is the average miss within what a perfect model shows 95% of the time?"""
    groups, luck = np.array_split(np.argsort(p), 10), np.random.default_rng(SEED)

    def gap(won: np.ndarray) -> float:
        return float(100 * np.mean([abs(p[g].mean() - won[g].mean()) for g in groups]))

    miss, most = gap(y), float(np.quantile([gap(luck.random(len(y)) < p) for _ in range(1000)], 0.95))
    return {"groups": [[round(100 * float(p[g].mean()), 1), round(100 * float(y[g].mean()), 1)] for g in groups], "miss": miss, "a perfect model stays under": most, "honest": miss <= most}


def shrink(games: list[dict], info: dict[str, dict]) -> float:
    """How much a draft gap should count: 1 is as fitted, less is more careful. Learned from blocks the weights have not seen."""
    y, block, gap = np.array([g["win"] for g in games], dtype=float), np.arange(len(games)) * 5 // len(games), np.zeros(len(games))
    for b in range(5):
        old, new = [g for g, k in zip(games, block) if k != b], [g for g, k in zip(games, block) if k == b]
        names, facts = sorted({c for g in old for c in g["champs"]}), learn_facts(old, info)
        gap[block == b] = table(new, names, facts, CHECKS)[:, :-1] @ weights(old, names, facts, CHECKS)[0][:-1]
    return float(fit(np.column_stack([gap, np.ones(len(y))]), y)[0][0])


def judge_again(games: list[dict], info: dict[str, dict]) -> dict:
    """The second try: gaps shrunk, everything learned from the older games, checked on the newest."""
    old, new = games[:-CHECK], games[-CHECK:]
    y, names, facts, less = np.array([g["win"] for g in new], dtype=float), sorted({c for g in old for c in g["champs"]}), learn_facts(old, info), shrink(old, info)
    b = weights(old, names, facts, CHECKS)[0]
    gap = less * (table(new, names, facts, CHECKS)[:, :-1] @ b[:-1])
    p, side = sigmoid(gap + b[-1]), np.full(len(y), np.mean([g["win"] for g in old]))
    slope, se = fit(np.column_stack([gap, np.ones(len(y))]), y)
    beats, h = better(error(p, y), error(side, y)), honesty(p, y)
    return {"games": len(y), "try": 2, "shrink": less, "beats side alone": beats, **h, "right": float(((p > 0.5) == y).mean()), "slope on new games": [float(slope[0] + k * se[0]) for k in (0, -1.96, 1.96)],
            "most drafts fall between": np.round(100 * np.quantile(p, [0.05, 0.95]), 1).tolist(), "pass": beats["pass"] and h["honest"]}


def judge(games: list[dict], info: dict[str, dict]) -> dict:
    """Five blocks by date, each predicted from the other four: strength against side alone, and strength with checks against strength."""
    y, block = np.array([g["win"] for g in games], dtype=float), np.arange(len(games)) * 5 // len(games)
    p = {k: np.zeros(len(y)) for k in ("side", "strength", "with checks")}
    for b in range(5):
        old, new = [g for g, k in zip(games, block) if k != b], [g for g, k in zip(games, block) if k == b]
        names, facts = sorted({c for g in old for c in g["champs"]}), learn_facts(old, info)
        p["side"][block == b] = np.mean([g["win"] for g in old])
        for k, checks in (("strength", ()), ("with checks", CHECKS)):
            p[k][block == b] = sigmoid(table(new, names, facts, checks) @ weights(old, names, facts, checks)[0])
    adds = better(error(p["with checks"], y), error(p["strength"], y))
    use = "with checks" if adds["pass"] else "strength"
    chosen = p[use]
    return {"games": len(y), "strength": better(error(p["strength"], y), error(p["side"], y)), "checks add": adds, "uses": use, "right": float(((chosen > 0.5) == y).mean()), **honesty(chosen, y),
            "most drafts fall between": np.round(100 * np.quantile(chosen, [0.05, 0.95]), 1).tolist()}


def build(games: list[dict], info: dict[str, dict], checks: tuple[str, ...], less: float = 1.0) -> dict:
    """What the page needs to work out a draft by itself. Strength and checks are on the log-odds scale."""
    names, facts = sorted({c for g in games for c in g["champs"]}), learn_facts(games, info)
    b, _ = weights(games, names, facts, checks)
    b[:-1] *= less
    power, seats = dict(zip(names, b.tolist())), [Counter() for _ in range(5)]
    for g in games:
        for i, c in enumerate(g["champs"]):
            seats[i % 5][c] += 1
    total = 2 * len(games)
    marks = [wrong(t, facts) for g in games for t in (g["champs"][:5], g["champs"][5:])]
    champs = {}
    for c in names:
        played = [s[c] for s in seats]
        n = sum(played)
        if n >= KNOWN:
            champs[c] = {"power": round(power[c], 4), "games": n, "seats": [i for i in range(5) if played[i] / n >= OFF_ROLE], "picked": [round(v / total, 5) for v in played],
                         "dealt": [round(v) for v in facts["dealt"][c][:2]], "tank": info.get(c, {}).get("tank", False)}
    return {"champs": champs, "side": float(b[-1]), "usual": [round(sum(power[c] * n for c, n in s.items()) / total, 4) for s in seats], "mix": facts["mix"],
            "checks": {k: {"weight": float(b[len(names) + i]), "often": round(float(np.mean([m[k] for m in marks])), 4)} for i, k in enumerate(checks)},
            "games": len(games), "until": max(g["date"] for g in games)}


def own_side(drafts: list[dict], off: tuple[float, float]) -> tuple[np.ndarray, np.ndarray]:
    """Each game twice, as blue sees it and then as red does: the team's own mastery by seat on a log scale, and its account level."""
    seats, level = np.zeros((2, len(drafts), 5)), np.zeros((2, len(drafts)))
    for n, d in enumerate(drafts):
        for side, gain in enumerate(taken_off(d, off)):
            team = d["players"][5 * side : 5 * side + 5]
            seats[side, n] = np.log10([1000 + before_game(p[0], gain) for p in team])
            level[side, n] = np.log([max(1, p[1]) for p in team]).mean()
    return seats, level


def learn_mastery(seats: np.ndarray, level: np.ndarray, base: np.ndarray, y: np.ndarray) -> dict:
    """What a team's own mastery is worth when the other team's is unknown, on top of the draft (`base`). Account level is held level, so an old account isn't read as practice."""
    usual = seats.mean(axis=(0, 1))
    x = np.column_stack([(seats - usual).mean(axis=2).ravel(), (level - level.mean()).ravel()])
    return {"weight": float(fit(x, np.concatenate([y, 1 - y]), base=np.concatenate([base, -base]))[0][0]), "usual": usual.tolist()}


def draft_gap(room: dict, drafts: list[dict]) -> np.ndarray:
    """Blue's draft on the log-odds scale, without any mastery. A champion the room has too few games of counts as the usual pick."""
    teams = [[c if (c := key_of(name)) in room["champs"] else None for name in d["champs"]] for d in drafts]
    p = np.array([chance(room, t[:5], t[5:]) for t in teams])
    return np.log(p / (1 - p))


def judge_mastery(drafts: list[dict], room: dict, off: tuple[float, float]) -> dict:
    """Five blocks by date, mastery learned from the other four. Our own side only, because the other team's mastery is never known."""
    drafts = sorted(drafts, key=lambda d: d["date"])
    y, base, (seats, level) = np.array([d["win"] for d in drafts], dtype=float), draft_gap(room, drafts), own_side(drafts, off)
    block, add = np.arange(len(y)) * 5 // len(y), np.zeros((2, len(y)))
    for b in range(5):
        old, new = block != b, block == b
        m = learn_mastery(seats[:, old], level[:, old], base[old], y[old])
        add[:, new] = m["weight"] * (seats[:, new] - m["usual"]).mean(axis=2)
    p = np.array([sigmoid(base + add[0]), sigmoid(-base + add[1])])
    red = np.arange(len(y)) % 2  # one side per game for the honesty check, so no game counts twice
    adds = better((error(p[0], y) + error(p[1], 1 - y)) / 2, error(sigmoid(base), y))
    h = honesty(np.where(red, p[1], p[0]), np.where(red, 1 - y, y))
    return {"games": len(y), "mastery adds": adds, **h, "right": float(np.mean([(p[0] > 0.5) == y, (p[1] > 0.5) == 1 - y])),
            "most drafts fall between": np.round(100 * np.quantile(p, [0.05, 0.95]), 1).tolist(), "pass": adds["difference"] < 0 and h["honest"]}


def ours(room: dict, points: list[float | None]) -> float:
    """What our own mastery adds on the log-odds scale. An empty seat or an unknown player counts as usual. The page does the same sum."""
    m = room["mastery"]
    return m["weight"] / 5 * sum(np.log10(1000 + p) - m["usual"][i] for i, p in enumerate(points) if p is not None)


def chance(room: dict, blue: list[str | None], red: list[str | None]) -> float:
    """Blue's win chance. An empty seat counts as the usual pick there. The page does the same sums in JavaScript."""
    z = room["side"]
    for team, sign in ((blue, 1), (red, -1)):
        z += sign * sum(room["champs"][c]["power"] if c else room["usual"][i] for i, c in enumerate(team))
        for k, v in room["checks"].items():
            z += sign * v["weight"] * mark(room, k, team)
    return float(sigmoid(np.array(z)))


def mark(room: dict, check: str, team: list[str | None]) -> float:
    """1 if the check went wrong, 0 if not, and how often it usually does while the team is unfinished."""
    if check == "role" and any(c and i not in room["champs"][c]["seats"] for i, c in enumerate(team)):
        return 1.0
    if not all(team):
        return room["checks"][check]["often"]
    if check == "role":
        return 0.0
    if check == "front line":
        return float(not any(room["champs"][c]["tank"] for c in team))
    return float(one_sided(team, {"dealt": {c: v["dealt"] for c, v in room["champs"].items()}}) > room["mix"])


def gains() -> tuple[float, float]:
    """Points a win and a loss add, from our own games."""
    g = measure(saved())
    if not g:
        raise SystemExit("Not enough of our own games yet to know what a win and a loss add.")
    return g["win"], g["loss"]


def main() -> None:
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    out = {"test": RESULT, "again": SECOND, "mastery": THIRD}.get(what)
    if out:
        if out.exists():
            raise SystemExit(f"This test has already been run: {out}. It runs once, so the answer can't be picked from several tries.")
        games, info = ranked(), champions()
        if what == "mastery":
            drafts = collected()
            earlier = [g for g in games if g["date"] < min(d["date"] for d in drafts)]
            r = judge_mastery(drafts, build(earlier, info, CHECKS, shrink(earlier, info)), gains())
        else:
            r = judge(games[:-CHECK], info) if what == "test" else judge_again(games, info)
        out.write_text(json.dumps(r, indent=1), encoding="utf-8")
        print(json.dumps(r, indent=1))
    elif what == "build":
        games, info = ranked(), champions()
        room = {**build(games, info, CHECKS, shrink(games, info)), "show": json.loads(SECOND.read_text(encoding="utf-8"))["pass"]}
        if THIRD.exists() and json.loads(THIRD.read_text(encoding="utf-8"))["pass"]:
            drafts = collected()
            room["mastery"] = learn_mastery(*own_side(drafts, gains()), draft_gap(room, drafts), np.array([d["win"] for d in drafts], dtype=float))
        NUMBERS.write_text(json.dumps(room), encoding="utf-8")
        print(f"{len(room['champs'])} champions from {room['games']:,} games")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
