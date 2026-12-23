"""One player's game: the numbers, what went well and what to work on next.

The advice comes from fixed rules, not taste. Each stat is compared with the average pro in the same role (1,768 pro games
of 2026, counted by the same code) and with the player's own usual. Almost everyone in Gold is short of a pro on farm, wards
and early deaths, so the advice picks what was well short of pro level and slipped most from that player's usual.
Gold is shown but never judged: Gold games have about 2.5 times the kills of pro games, which pushes it up.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from flexreview.measure import alone
from flexreview.moments import clock, join
from flexreview.timeline import PITS, ROLES, near, read

CS_GOLD = 20  # rough gold for one CS
SHORT = 0.6  # how far below the pro average (in pro standard deviations) before a stat becomes advice
NEED = 5  # games in a role before "your usual" is shown
FEWER = ("deaths15", "deaths", "alone")  # better when lower
JUDGED = ("cs15", "cs_late", "deaths15", "deaths", "alone", "share", "setup", "vision")


def numbers(g: dict, stats: list[dict] | None, i: int) -> dict:
    """Everything counted for player i (0-9)."""
    fr, me, team = g["frames"], i + 1, 0 if i < 5 else 5
    end, minutes = len(fr) - 1, max(1, len(fr) - 1)
    deaths = [k for k in g["kills"] if k[2] == me]
    ours = [k for k in g["kills"] if team < k[1] <= team + 5]
    out: dict = {"deaths": len(deaths), "alone": sum(alone(g, k, team) for k in deaths),
                 "share": 100 * sum(k[1] == me or me in k[3] for k in ours) / max(1, len(ours))}
    if end > 15:
        out["cs15"], out["gold15"] = fr[15][i][4], fr[15][i][2]
        out["deaths15"] = sum(k[0] <= 900 for k in deaths)
        out["kills15"] = sum(k[1] == me or me in k[3] for k in ours if k[0] <= 900)
    if end >= 20:
        out["cs_late"] = (fr[end][i][4] - fr[15][i][4]) / (end - 15)
    pits = [(m[0], PITS[m[2]]) for m in g["monsters"] if m[2] in ("DRAGON", "BARON_NASHOR") and m[0] > 75]
    if len(pits) >= 3:
        out["setup_n"] = len(pits)
        out["setup_got"] = sum(near(fr[min(end, int((t - 15) // 60))][i], pit) for t, pit in pits)
        out["setup"] = 100 * out["setup_got"] / len(pits)
    if stats:
        s = stats[i]
        out.update(cs=s["cs"] / minutes, vision=s["vision"] / minutes, pinks=s["pinks"], damage=s["damage"] / minutes)
    return out


def game_rows(g: dict) -> list[tuple[str, int, dict, dict]]:
    """(player, role, their numbers, their opponent's) for one stack game."""
    info, us = g["info"], 0 if g["info"]["blue"] else 5
    return [(info["names"][r], r, numbers(g, info.get("stats"), us + r), numbers(g, info.get("stats"), 5 - us + r)) for r in range(5)]


def history(folder: Path, gid: str = "") -> list[tuple[str, int, dict, dict]]:
    """The rows of every saved stack game, or only of those played before `gid`, so a later game never changes an older review."""
    games = {f.name.split(".")[0]: read(f) for f in sorted(folder.glob("*.json.gz"))}
    end = games[gid]["info"]["date"] if gid else float("inf")
    return [row for g in games.values() if g["info"]["date"] < end for row in game_rows(g)]


def judged(role: str) -> tuple[str, ...]:
    """Supports aren't there to farm, and buy most of the control wards."""
    return (*(k for k in JUDGED if k not in ("cs15", "cs_late")), "pinks") if role == "sup" else JUDGED


def usual(past: list, name: str, role: int) -> tuple[dict[str, float], dict[str, float], dict[str, float]]:
    """Their average in this role, how much it varies, and the level they reach in their best quarter of games."""
    mine = [a for n, r, a, _ in past if n == name and r == role]
    values = {k: v for k in {k for a in mine for k in a} if len(v := [a[k] for a in mine if k in a]) >= NEED}
    return ({k: float(np.mean(v)) for k, v in values.items()}, {k: max(float(np.std(v)), 1e-6) for k, v in values.items()},
            {k: float(np.percentile(v, 75)) for k, v in values.items()})


def cs_slump(g: dict, i: int, pace: list[float], span: int = 4) -> tuple[int, int, float] | None:
    """The four minutes before 15 in which the most CS was lost to the pro pace: (from, to, CS)."""
    gap = [f[i][4] - p for f, p in zip(g["frames"][:16], pace)]
    if len(gap) < 16:
        return None
    a = min(range(len(gap) - span), key=lambda m: gap[m + span] - gap[m])
    return a, a + span, gap[a] - gap[a + span]


def arrow_count(value: float, pro: dict, k: str) -> int:
    """How far from the average pro, in pro standard deviations: 0 about equal (under 0.25), 1 slight, 2 urgent (from 2).
    Positive is above the pro average, whether or not that is good."""
    z = (value - pro["mean"][k]) / max(pro["sd"][k], 1e-6)
    return 0 if abs(z) < 0.25 else (1 if z > 0 else -1) * (2 if abs(z) >= 2 else 1)


def place(value: float, pro: dict, k: str) -> float:
    """Where to draw a value on a line with the average pro in the middle: 0 to 100, the ends being 3 standard deviations away."""
    return 50 + 50 * max(-3.0, min(3.0, (value - pro["mean"][k]) / max(pro["sd"][k], 1e-6))) / 3


def times(kills: list, most: int = 4) -> str:
    t = [clock(k[0]) for k in kills]
    return join(t) if len(t) <= most else ", ".join(t[:most]) + f" and {len(t) - most} more"


def n_of(n: float, word: str) -> str:
    return f"{n:.0f} {word}{'' if round(n) == 1 else 's'}"


def went_well(k: str, a: dict, pro: dict) -> str:
    x, y = a[k], pro[k]
    return {"cs15": f"{x:.0f} CS at 15, pro average {y:.0f}", "cs_late": f"{x:.1f} CS a minute after 15, pro average {y:.1f}",
            "deaths15": f"{n_of(x, 'early death')}, pro average {y:.1f}", "deaths": f"{n_of(x, 'death')}, pro average {y:.1f}",
            "alone": "never caught alone" if x == 0 else f"caught alone {n_of(x, 'time')}, pro average {y:.1f}", "share": f"in on {x:.0f}% of kills, pro average {y:.0f}%",
            "setup": f"there before {a.get('setup_got')} of {a.get('setup_n')} dragons and Barons, pro average {y:.0f}%",
            "vision": f"vision score {x:.1f} a minute, pro average {y:.1f}", "pinks": f"{x:.0f} control wards, pro average {y:.0f}"}[k]


def suggest(k: str, g: dict, i: int, a: dict, pro: dict, mean: dict, best: dict, role: str) -> tuple[str, str, str]:
    """(title, what the numbers show, something to try) for one stat."""
    team = 0 if i < 5 else 5
    dead = [d for d in g["kills"] if d[2] == i + 1]
    y = pro["mean"][k]

    def usually(f: str) -> str:
        return f" Your usual is {f.format(mean[k])}." if k in mean else ""

    def aim(f: str, unit: str) -> str:
        return f" Aim for {f.format(best[k])} {unit} first, which you reach in your better games." if k in best and best[k] > a[k] * 1.05 else ""

    if k == "cs15":
        text = f"{a[k]:.0f} CS at 15, the average pro has {y:.0f}. That's roughly {(y - a[k]) * CS_GOLD:,.0f} gold.{usually('{:.0f}')}"
        s = cs_slump(g, i, pro["cs_pace"])
        if s and s[2] >= 12:
            inside = [d for d in dead if s[0] * 60 <= d[0] <= s[1] * 60]
            text += f" You fell behind most from {s[0]} to {s[1]} minutes" + (f", around your death{'s' if len(inside) > 1 else ''} at {times(inside)}." if inside else ".")
        tip = "Clear the camps on one side before looking for a fight." if role == "jng" else "Push the wave in before you leave lane, so you don't lose it to the tower."
        return "Clear more camps early" if role == "jng" else "Farm more in lane", text, tip + aim("{:.0f}", "CS by 15")
    if k == "cs_late":
        return ("Keep farming after 15", f"{a[k]:.1f} CS a minute after 15, the average pro has {y:.1f}.{usually('{:.1f}')}",
                "Pick up a side wave or a camp on the way to each fight." + aim("{:.1f}", "a minute"))
    if k == "deaths15":
        early = [d for d in dead if d[0] <= 900]
        jungler = 7 - team  # their jungler's number
        ganks = sum(d[1] == jungler or jungler in d[3] for d in early)
        text = f"{n_of(a[k], 'death')} before 15 ({times(early)}), the average pro has {y:.1f}.{usually('{:.1f}')}"
        if role != "jng" and ganks:
            text += f" Their jungler was in on {ganks}."
        tip = ("Check where their mid and support are before you go into their jungle." if role == "jng" else
               "Ward the river before you push, and stay back when their jungler isn't showing." if ganks * 2 >= len(early) else "Back off earlier when they have the better trade, even if it costs a few CS.")
        return "Die less early", text, tip
    if k == "deaths":
        return ("Die less in the later fights", f"{n_of(a[k], 'death')}, the average pro has {y:.1f}.{usually('{:.1f}')} After 15 they came at {times([d for d in dead if d[0] > 900])}.",
                "Watch those back and look for the same mistake twice.")
    if k == "alone":
        return ("Stay closer to the team", f"Caught with no teammate near at {times([d for d in dead if alone(g, d, team)])}. The average pro is caught {y:.1f} times a game.",
                "Before you go past your last ward, check that someone can reach you.")
    if k == "share":
        return ("Join more of the fights", f"In on {a[k]:.0f}% of your team's kills, the average pro is in on {y:.0f}%.{usually('{:.0f}%')}",
                "Look at the map after each wave or camp and move with your team when a fight is starting.")
    if k == "setup":
        return ("Get to dragon and Baron earlier", f"There before {a['setup_got']} of {a['setup_n']} dragons and Barons ({a[k]:.0f}%), the average pro for {y:.0f}%.{usually('{:.0f}%')}",
                "Finish your wave and start walking about a minute before it spawns.")
    if k == "vision":
        return ("Ward more", f"Vision score {a[k]:.1f} a minute, the average pro has {y:.1f}.{usually('{:.1f}')} You bought {n_of(a['pinks'], 'control ward') if a['pinks'] else 'no control wards'}, a pro buys {pro['mean']['pinks']:.0f}.",
                "Buy a control ward each time you go back, and use your trinket when it's ready." + aim("{:.1f}", "a minute"))
    return ("Buy more control wards", f"{a[k]:.0f} all game, the average pro buys {y:.0f}.{usually('{:.0f}')}", "Keep one in your bag, and place it a minute before dragon or Baron.")


def advice(g: dict, i: int, a: dict, pro: dict, own: tuple[dict, dict, dict], role: str) -> dict:
    """What went well, and up to two things to work on."""
    mean, vary, best = own
    sign = {k: -1 if k in FEWER else 1 for k in a}
    gap = {k: sign[k] * (a[k] - pro["mean"][k]) / max(pro["sd"][k], 1e-6) for k in judged(role) if k in a}
    slip = {k: sign[k] * (a[k] - mean[k]) / vary[k] if k in mean else 0.0 for k in gap}
    short = [k for k in gap if gap[k] <= -SHORT]
    # half weight on the distance to a pro, full weight on slipping from their own usual
    picks = sorted((k for k in short if k not in mean or slip[k] < 0.35), key=lambda k: gap[k] / 2 + slip[k])
    if "deaths15" in picks and "deaths" in picks:  # say it once
        picks.remove(max(("deaths15", "deaths"), key=picks.index))
    work = [suggest(k, g, i, a, pro, mean, best, role) for k in picks[:2]]
    if not work and short:
        title, text, tip = suggest(min(short, key=gap.__getitem__), g, i, a, pro, mean, best, role)
        work = [(f"Next step: {title[0].lower()}{title[1:]}", f"Better than your usual, and still the furthest from pro level. {text}", tip)]
    good = sorted((k for k in gap if gap[k] >= 0 and not (k == "alone" and a[k] > 0)), key=lambda k: -gap[k])
    if "deaths15" in good and "deaths" in good:
        good.remove(max(("deaths15", "deaths"), key=good.index))
    lines = [went_well(k, a, pro["mean"]) for k in good]
    if not lines and slip and max(slip.values()) > 0.35:  # nothing at pro level, so credit the best improvement on their usual
        k = max(slip, key=slip.__getitem__)
        lines = [went_well(k, a, pro["mean"]) + f", better than your usual {mean[k]:.1f}"]
    return {"good": lines[:2], "work": work}


def breakdown(d: dict, past: list, pros: dict) -> list[dict]:
    """The five players' sections."""
    g, info, us = d["g"], d["info"], d["us"]
    cells = [("CS at 15", "cs15", "{:.0f}"), ("CS a minute after 15", "cs_late", "{:.1f}"), ("Early deaths", "deaths15", "{:.0f}"), ("Deaths", "deaths", "{:.0f}"),
             ("In on kills", "share", "{:.0f}%"), ("There before dragon or Baron", "setup", "{:.0f}%"), ("Vision a minute", "vision", "{:.1f}"),
             ("Control wards", "pinks", "{:.0f}"), ("Gold at 15", "gold15", "{:,.0f}")]
    out = []
    for r, role in enumerate(ROLES):
        a, own, pro = numbers(g, info.get("stats"), us + r), usual(past, info["names"][r], r), pros[role]
        table = []
        for label, k, f in cells:
            if k not in a or (role == "sup" and k in ("cs15", "cs_late")):
                continue
            wide = "{:.1f}" if f == "{:.0f}" and k != "cs15" else f  # averages of small counts need a decimal
            way = -1 if k in FEWER else 1
            at_pro, slipped = way * (a[k] - pro["mean"][k]) >= 0, k not in own[0] or way * (a[k] - own[0][k]) < 0
            far = arrow_count(a[k], pro, k)
            shade = 0 if k == "gold15" else 1 if at_pro else -1 if slipped and far else 0
            table.append({"label": label, "you": f.format(a[k]), "pro": wide.format(pro["mean"][k]), "usual": wide.format(own[0][k]) if k in own[0] else "", "shade": shade,
                          "far": far, "at": place(a[k], pro, k), "usual_at": place(own[0][k], pro, k) if k in own[0] else None})
        out.append({**advice(g, us + r, a, pro, own, role), "table": table})
    return out
