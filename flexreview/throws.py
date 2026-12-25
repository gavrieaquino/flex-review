"""How leads get thrown: how often a lead is held, and the first thing that goes wrong when it isn't.

The rules were fixed in docs/plans/throws_deaths_replay.md before anything was counted. Pro teams are sorted by the same code.
"""

from __future__ import annotations

from collections import Counter

from flexreview.measure import alone
from flexreview.moments import clock
from flexreview.patterns import clear
from flexreview.timeline import near

LEAD, LEVEL, GAP = 70, 50, 20  # win chance that counts as a lead; level; seconds between kills in one fight
STARTS = {
    "alone": ("Caught alone", "One of us died with no teammate near."),
    "short": ("Fought with fewer players", "We lost a fight where they had more players nearby."),
    "even": ("Lost an even fight", "We lost a fight without being short of players."),
    "objective": ("Gave up a dragon or Baron", "They took it before any lost fight."),
    "tower": ("Gave up a tower", "They took it before any lost fight."),
    "slow": ("Bit by bit", "No single event started it."),
}


def slipped(wc: list[float]) -> int | None:
    """The last minute with a lead. The last saved position is left out, because it is taken as the game ends."""
    return max((m for m, v in enumerate(wc[:-1]) if v > LEAD), default=None)


def lost_fights(g: dict, us: int, start: float, end: float) -> list[list]:
    """Runs of kills between two moments in which more of us died than of them."""
    runs: list[list] = []
    for k in (k for k in g["kills"] if start < k[0] <= end):
        if runs and k[0] - runs[-1][-1][0] <= GAP:
            runs[-1].append(k)
        else:
            runs.append([k])
    return [r for r in runs if 2 * sum(us < k[2] <= us + 5 for k in r) > len(r)]


def first_wrong(g: dict, us: int, wc: list[float], m: int) -> tuple[str, float, int | None]:
    """(type, second, who died first) for the first thing that went against us after the lead was last seen at minute m."""
    until = next((n for n in range(m + 1, len(wc)) if wc[n] < LEVEL), len(wc) - 1)
    start, end, theirs = m * 60, until * 60 if until < len(wc) - 1 else float("inf"), 200 if us == 0 else 100
    found: list[tuple[float, str, int | None]] = []
    fight = next(iter(lost_fights(g, us, start, end)), None)
    if fight:
        dead = [k for k in fight if us < k[2] <= us + 5]
        t, _, victim, _, x, y = dead[0]
        f = g["frames"][min(len(g["frames"]) - 1, int(fight[0][0] // 60))]
        ours, others = (sum(near(f[s + i], (x, y)) for i in range(5)) if x is not None else 0 for s in (us, 5 - us))
        found.append((t, "alone" if len(dead) == 1 and alone(g, dead[0], us) else "short" if ours < others else "even", victim))
    found += [(o[0], "objective", None) for o in g["monsters"] if o[1] == theirs and o[2] in ("DRAGON", "BARON_NASHOR") and start < o[0] <= end][:1]
    found += [(o[0], "tower", None) for o in g["towers"] if o[1] == theirs and start < o[0] <= end][:1]
    if not found:
        return "slow", float(start), None
    t, kind, victim = min(found, key=lambda x: x[0])
    return kind, t, victim


def count(teams: list[tuple[dict, int, list[float], bool]]) -> dict:
    """Leads, leads held and how the thrown ones began, for (game, 0 or 5, win chance, won) of each team."""
    led = [(g, us, wc, won, m) for g, us, wc, won in teams if (m := slipped(wc)) is not None]
    starts = Counter(first_wrong(g, us, wc, m)[0] for g, us, wc, won, m in led if not won)
    return {"leads": len(led), "held": sum(x[3] for x in led), "starts": {k: starts[k] for k in STARTS}}


def data(prepared: list[dict], pro: dict | None) -> dict | None:
    """What the page shows. Games are numbered from the oldest, as on the rest of the page."""
    if not pro:
        return None
    ours = [(d["g"], d["us"], d["wc"], bool(d["info"]["win"])) for d in prepared]
    us, them = count(ours), count([(g, 5 - s, [100 - v for v in wc], not won) for g, s, wc, won in ours])
    games: dict[str, list] = {k: [] for k in STARTS}
    for number, (d, (g, s, wc, won)) in enumerate(zip(prepared, ours), 1):
        m = slipped(wc)
        if won or m is None:
            continue
        kind, t, victim = first_wrong(g, s, wc, m)
        who = f"{d['champs'][victim - 1]} died" if victim else {"objective": "They took it", "tower": "The tower fell"}.get(kind, "It turned")
        games[kind].append({"id": number, "t": round(t), "text": f"{who} at {clock(t)}. We were at {wc[m]:.0f}%."})
    n, k = sum(us["starts"].values()), sum(pro["starts"].values())
    rate = {name: {"held": c["held"], "leads": c["leads"], "share": round(100 * c["held"] / max(1, c["leads"]))} for name, c in (("us", us), ("them", them), ("pro", pro))}
    return {"rate": rate, "clear": clear(us["held"], us["leads"], pro["held"], pro["leads"]), "thrown": n,
            "starts": [{"title": t, "text": about, "count": us["starts"][key], "share": round(100 * us["starts"][key] / max(1, n)), "pro": round(100 * pro["starts"][key] / max(1, k)),
                        "clear": clear(us["starts"][key], n, pro["starts"][key], k), "games": games[key][::-1]} for key, (t, about) in STARTS.items()]}
