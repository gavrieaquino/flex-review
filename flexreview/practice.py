"""The practice loop: pick one habit, freeze today's number and the rule, play 20 games, get one verdict.

`start` writes practice.json (the rule, no names; commit it before playing) and data/practice/HABIT.json (each player's usual,
which stays on this laptop). practice.json holds a fingerprint of that second file, so a changed baseline is noticed.

The verdict compares each player with their own usual in the role they played, so a different lineup does not look like a
change. It is read once, after 20 games: improved if the 95% interval of the change is above zero, worse if below, otherwise
no clear change. A pass means the habit improved. It does not prove that practice is why.

Run:  .venv/Scripts/python.exe -m flexreview.practice start cs15
      .venv/Scripts/python.exe -m flexreview.practice            how far along, or the verdict
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys

import numpy as np

from flexreview.paths import ROOT
from flexreview.players import numbers
from flexreview.timeline import read

RULE, GAMES, BASE = ROOT / "practice.json", 20, 40
# name, seats counted (0-4 top to support), better when: +1 higher, -1 lower, number format. Only habits that 20 games can judge.
HABITS = {
    "cs15": ("CS at 15 minutes", (0, 1, 2, 3), 1, "{:.0f}", "Everyone but the support: push the wave in before you leave lane, and take a camp or wave on the way back."),
    "deaths15": ("Deaths before 15 minutes, per player", (0, 1, 2, 3, 4), -1, "{:.1f}", "Back off sooner when the enemy jungler isn't showing."),
    "alone": ("Times caught alone, per player", (0, 1, 2, 3, 4), -1, "{:.1f}", "Before going past your last ward, check that someone can reach you."),
}


def rows(g: dict, habit: str) -> list[tuple[str, int, float]]:
    """(player, seat, value) for the roster players this habit counts in one game."""
    info, us = g["info"], 0 if g["info"]["blue"] else 5
    out = []
    for r in HABITS[habit][1]:
        a = numbers(g, info.get("stats"), us + r)
        if info["roster"][r] and habit in a:
            out.append((info["names"][r], r, float(a[habit])))
    return out


def usuals(games: list[list]) -> dict[str, float]:
    """Each player's average per seat, pulled towards everyone's average in that seat when they have few games there."""
    seat: dict[int, list] = {}
    own: dict[tuple, list] = {}
    for n, r, v in (x for g in games for x in g):
        seat.setdefault(r, []).append(v)
        own.setdefault((n, r), []).append(v)
    out = {f"*|{r}": float(np.mean(v)) for r, v in seat.items()}
    return out | {f"{n}|{r}": float((sum(v) + 5 * out[f"*|{r}"]) / (len(v) + 5)) for (n, r), v in own.items()}


def change(game: list, usual: dict[str, float]) -> float:
    """How far this game was from what these players usually do."""
    return float(np.mean([v - usual.get(f"{n}|{r}", usual[f"*|{r}"]) for n, r, v in game]))


def t95(df: float) -> float:
    """The 97.5% point of Student's t, by the usual series (within 0.01 for df of 15 or more)."""
    z = 1.959964
    return z + (z**3 + z) / (4 * df) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * df**2)


def compare(before: list[float], after: list[float]) -> tuple[float, float, float]:
    """Change in the mean with its 95% interval (Welch, which allows the two spreads to differ)."""
    a, b = np.array(before), np.array(after)
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    d, half = float(b.mean() - a.mean()), t95(df) * float((va + vb) ** 0.5)
    return d, d - half, d + half


def stack_games() -> list[dict]:
    return sorted((read(f) for f in (ROOT / "data" / "stack").glob("*.json.gz")), key=lambda g: g["info"]["date"])


def freeze(games: list[dict], habit: str, now: float) -> tuple[dict, dict]:
    """The rule (safe to commit) and the private baseline, from the newest 40 games."""
    used = [x for g in games if g["info"]["date"] < now and (x := rows(g, habit))][-BASE:]
    if len(used) < BASE:
        raise SystemExit(f"{len(used)} usable games; {BASE} are needed for a baseline")
    usual = usuals(used)
    base = {"habit": habit, "usual": usual, "before": [change(g, usual) for g in used], "level": float(np.mean([np.mean([v for *_, v in g]) for g in used]))}
    need = 2.8 * float(np.std(base["before"], ddof=1)) * (1 / BASE + 1 / GAMES) ** 0.5
    return {"habit": habit, "name": HABITS[habit][0], "better": "higher" if HABITS[habit][2] > 0 else "lower", "started": now, "date": dt.datetime.fromtimestamp(now / 1000).strftime("%Y-%m-%d"),
            "baseline_games": BASE, "practice_games": GAMES, "now": round(base["level"], 2), "target": round(base["level"] + HABITS[habit][2] * need, 2),
            "verdict_rule": "Welch 95% interval of the change in how far each game is from the players' own usual: "
                            + ("above zero improved, below zero worse" if HABITS[habit][2] > 0 else "below zero improved, above zero worse") + ", otherwise no clear change",
            "fingerprint": hashlib.sha256(json.dumps(base, sort_keys=True).encode()).hexdigest()}, base


def progress(rule: dict, base: dict, games: list[dict]) -> dict:
    """Games played so far and, only once there are 20, the verdict."""
    if hashlib.sha256(json.dumps(base, sort_keys=True).encode()).hexdigest() != rule["fingerprint"]:
        raise SystemExit("The saved baseline no longer matches practice.json, so the verdict can't be trusted.")
    played = [x for g in games if g["info"]["date"] >= rule["started"] and (x := rows(g, rule["habit"]))][: rule["practice_games"]]
    out = {**rule, "played": len(played), "level": float(np.mean([np.mean([v for *_, v in g]) for g in played])) if played else None, "tip": HABITS[rule["habit"]][4],
           "format": HABITS[rule["habit"]][3], "verdict": None}
    if len(played) == rule["practice_games"]:
        sign = HABITS[rule["habit"]][2]
        d, lo, hi = compare(base["before"], [change(g, base["usual"]) for g in played])
        out.update(change=d, low=lo, high=hi, verdict="improved" if sign * (lo if sign > 0 else hi) > 0 else "worse" if sign * (hi if sign > 0 else lo) < 0 else "no clear change")
    return out


def current(games: list[dict]) -> dict | None:
    if not RULE.exists():
        return None
    rule = json.loads(RULE.read_text(encoding="utf-8"))
    private = ROOT / "data" / "practice" / f"{rule['habit']}.json"
    return progress(rule, json.loads(private.read_text(encoding="utf-8")), games) if private.exists() else None


def sentence(p: dict) -> str:
    """The state of the loop in plain words."""
    f = p["format"].format
    if p["verdict"]:
        by = f"{abs(p['change']):.1f} {'higher' if p['change'] > 0 else 'lower'} than our usual, with a range of {p['low']:+.1f} to {p['high']:+.1f}"
        return f"After {p['played']} games: {p['verdict']}. {p['name']} was {by}. This says whether the habit changed, not why."
    so_far = f" We average {f(p['level'])} so far." if p["played"] else ""
    return f"We started at {f(p['now'])}. Around {f(p['target'])} would be a clear improvement. {p['played']} of {p['practice_games']} games played.{so_far} The verdict comes after game {p['practice_games']}."


def main() -> None:
    games = stack_games()
    if sys.argv[1:2] == ["start"]:
        habit = sys.argv[2] if len(sys.argv) > 2 else ""
        if habit not in HABITS:
            raise SystemExit(f"choose one of: {', '.join(HABITS)}")
        now = current(games)
        if now and not now["verdict"]:
            raise SystemExit(f"{now['name']} is still running ({now['played']} of {now['practice_games']} games). Finish it first, so the verdict stays fair.")
        rule, base = freeze(games, habit, dt.datetime.now().timestamp() * 1000)
        private = ROOT / "data" / "practice" / f"{habit}.json"
        private.parent.mkdir(parents=True, exist_ok=True)
        private.write_text(json.dumps(base), encoding="utf-8")
        RULE.write_text(json.dumps(rule, indent=1) + "\n", encoding="utf-8")
    p = current(games)
    print(f"{p['name']}. {sentence(p)}" if p else "Nothing started. Try: python -m flexreview.practice start cs15")


if __name__ == "__main__":
    main()
