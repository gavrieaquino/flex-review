"""What a player does well, for their own Home screen. The rules were fixed before looking at anyone's result.

Up to three, in this order, each only for the role they play most and never next to another player of ours:
1. At or better than the average pro in that role, the furthest ahead first.
2. Clearly ahead of the opponent in the same role, over all their games there (paired t, the same shared 5%). Those opponents are near our rank, which makes it the fairer yardstick.
   Added on 27 December, after the pro yardstick alone left most of us with nothing but "closest to pros".
3. Clearly better lately (`form`).
4. Only if there is nothing else: what is closest to the average pro. It says "closest", because it is still below.

What is already in the player's `work`, is one of their goals or is clearly slipping is left out. So is gold, which is high in Gold games (see players.py). Early deaths and all deaths count once.

`form` compares the last 10 games in that role with up to 30 before them. A change counts if its Welch interval leaves out zero. The interval is 95%
for all stats together (Bonferroni: 5% is shared between the 7 or 8 stats looked at), so for most players nothing will clear it.
"""

from __future__ import annotations

from statistics import NormalDist

import numpy as np

from flexreview.players import FEWER, judged
from flexreview.team_summary import COLUMNS

MOST, ENOUGH, RECENT, BEFORE, NEED = 3, 1, 10, 30, 15
SHOWN = {k: (label, f) for label, k, f in COLUMNS} | {"deaths": ("Deaths", "{:.1f}"), "alone": ("Times caught alone", "{:.1f}")}
# the strength as a title, and the start of its numbers
WORDS = {
    "cs15": ("Farms well early", "{} CS at 15"), "cs_late": ("Keeps farming after 15", "{} CS a minute after 15"), "deaths15": ("Stays alive early", "{} deaths before 15 a game"),
    "deaths": ("Doesn't die much", "{} deaths a game"), "alone": ("Rarely caught alone", "Caught alone {} times a game"), "share": ("Joins the fights", "In on {} of kills"),
    "setup": ("Gets to dragon and Baron in time", "There before {} of dragons and Barons"), "vision": ("Wards well", "Vision score {} a minute"), "pinks": ("Buys control wards", "{} control wards a game"),
}


def differs(before: list[float], after: list[float], looked_at: int) -> int:
    """1 for clearly higher, -1 for clearly lower, 0 if it could be luck. Welch's t, with 5% shared between the stats looked at."""
    a, b = np.array(before), np.array(after)
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    if va + vb < 1e-12:
        return 0
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    return clear(float(b.mean() - a.mean()), float((va + vb) ** 0.5), df, looked_at)


def clear(d: float, se: float, df: float, looked_at: int) -> int:
    z = NormalDist().inv_cdf(1 - 0.025 / looked_at)
    t = z + (z**3 + z) / (4 * df) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * df**2)  # Student's t, by the usual series
    return 0 if abs(d) <= t * se else 1 if d > 0 else -1


def ahead(past: list, name: str, seat: int, role: str) -> dict[str, tuple[float, float, float, int]]:
    """{stat: (how clear, theirs, the opponents', games)} where the player clearly beats the opponent in the same role, game by game."""
    stats, out = judged(role), {}
    for k in stats:
        v = np.array([(a[k], b[k]) for n, r, a, b in past if n == name and r == seat and k in a and k in b], float)
        if len(v) < NEED:
            continue
        d = (v[:, 0] - v[:, 1]) * (-1 if k in FEWER else 1)
        se = float(d.std(ddof=1) / len(d) ** 0.5)
        if se > 0 and clear(float(d.mean()), se, len(d) - 1, len(stats)) > 0:
            out[k] = (float(d.mean()) / se, float(v[:, 0].mean()), float(v[:, 1].mean()), len(v))
    return out


def changes(past: list, name: str, seat: int, role: str) -> dict[str, tuple[int, float, float]]:
    """{stat: (1 better or -1 worse, last 10, before)} for clear changes only. `past` is oldest first."""
    mine, stats, out = [a for n, r, a, _ in past if n == name and r == seat], judged(role), {}
    for k in stats:
        v = [a[k] for a in mine if k in a][-(RECENT + BEFORE):]
        if len(v) >= RECENT + NEED and (way := differs(v[:-RECENT], v[-RECENT:], len(stats))):
            out[k] = (-way if k in FEWER else way, float(np.mean(v[-RECENT:])), float(np.mean(v[:-RECENT])))
    return out


def strengths(past: list, p: dict | None, pro: dict, seat: int, goals: tuple[str, ...] = ()) -> dict:
    """`well` and `form` for one player. `p` is team_summary.pattern, or nothing with too few games. `goals` is what they are working on now."""
    if not p:
        return {"well": [], "form": None}
    moved = changes(past, p["name"], seat, p["seat"])
    form = {side: [{"label": SHOWN[k][0], "now": SHOWN[k][1].format(now), "before": SHOWN[k][1].format(old)} for k, (way, now, old) in moved.items() if way == want]
            for side, want in (("better", 1), ("worse", -1))}
    taken, well = {k for k, _ in p["work"]} | set(goals) | {k for k, (way, *_) in moved.items() if way < 0}, []
    if taken & {"deaths15", "deaths"}:
        taken |= {"deaths15", "deaths"}

    def add(k: str, title: str, text: str) -> None:
        if k not in taken and len(well) < MOST:
            well.append({"title": title, "text": text})
            taken.update(("deaths15", "deaths") if k in ("deaths15", "deaths") else (k,))

    best, shown = sorted(p["gap"], key=lambda k: -p["gap"][k]), lambda k, v: SHOWN[k][1].format(v)
    for k in best:
        if p["gap"][k] >= 0:
            add(k, WORDS[k][0], f"{WORDS[k][1].format(shown(k, p['mean'][k]))}, pro average {shown(k, pro['mean'][k])}")
    beats = ahead(past, p["name"], seat, p["seat"])
    for k in sorted(beats, key=lambda k: -beats[k][0]):
        _, mine, theirs, n = beats[k]
        add(k, WORDS[k][0], f"{WORDS[k][1].format(shown(k, mine))}, opponents in that role {shown(k, theirs)}, over {n} games")
    for k, (way, now, old) in moved.items():
        if way > 0:
            add(k, f"Getting better: {SHOWN[k][0][0].lower() if k != 'cs15' and k != 'cs_late' else 'C'}{SHOWN[k][0][1:]}", f"{shown(k, now)} in the last {RECENT} games, {shown(k, old)} before")
    for k in best:
        if len(well) < ENOUGH:
            add(k, "Closest to pros", f"{WORDS[k][1].format(shown(k, p['mean'][k]))}, pro average {shown(k, pro['mean'][k])}")
    return {"well": well, "form": form if moved else None}
