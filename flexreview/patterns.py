"""What repeats across the team's games: how they lose, where they stand before dragon and Baron, and a recap of each session.

The rules were fixed in docs/plans/patterns.md before anything was counted. These are descriptions, not tests, and not causes.
"""

from __future__ import annotations

import datetime as dt
from collections import Counter

import numpy as np

from flexreview.measure import near
from flexreview.moments import clock, first_to_watch
from flexreview.practice import rows
from flexreview.timeline import PITS, ROLES, zone

LOSSES = {  # each type in the order it is tried
    "lead": ("Threw a lead", "Our win chance went over 70%, and we still lost."),
    "early": ("Behind early, never back", "Under 40% at minute 15, and never level again."),
    "baron": ("Lost it at Baron", "They took a Baron while the game was still open, and we never got back to level."),
    "late": ("Close until the end", "Still at 40% or more in the last 5 minutes."),
    "slow": ("Slipped away", "None of the above. It got worse bit by bit."),
}
Z99 = 2.576
PLACES = ("pit", "top", "mid", "bot", "ours", "theirs", "base")  # ours and theirs: the jungle and river on each half of the map
HOURS = 3  # a longer break than this starts a new session
BETTER = {"cs15": ("CS at 15, lanes and jungle", "{:.0f}", 1), "deaths15": ("Deaths before 15 minutes", "{:.1f}", -1), "alone": ("Times caught alone", "{:.1f}", -1), "there": ("Players there before dragon or Baron", "{:.1f}", 1)}


def loss_type(wc: list[float], their_barons: list[float]) -> str:
    """The first type that fits, from the losing side's win chance by minute and the times (seconds) the winners took Baron."""
    if max(wc) > 70:
        return "lead"
    at = min(15, len(wc) - 1)
    if wc[at] < 40 and max(wc[at:]) < 50:
        return "early"
    for t in their_barons:
        m = min(int(t // 60), len(wc) - 1)
        if 30 <= wc[m] <= 70 and max(wc[m + 1:], default=0) < 50:
            return "baron"
    return "late" if max(wc[-6:]) >= 40 else "slow"


def clear(a: int, n: int, b: int, k: int) -> bool:
    """Does a 99% range for the difference between a of n and b of k leave out zero?"""
    if not n or not k:
        return False
    p, q = (a + 1) / (n + 2), (b + 1) / (k + 2)  # one added each way, so a count of zero does not look certain
    return abs(p - q) > Z99 * (p * (1 - p) / n + q * (1 - q) / k) ** 0.5


def how_we_lose(prepared: list[dict]) -> list[dict]:
    """Our losses by type, next to how the other teams lost to us."""
    ours: dict[str, list[dict]] = {k: [] for k in LOSSES}
    theirs: Counter = Counter()
    for number, d in enumerate(prepared, 1):
        win, winner = d["info"]["win"], 100 if (d["us"] == 0) == d["info"]["win"] else 200
        barons = [m[0] for m in d["g"]["monsters"] if m[2] == "BARON_NASHOR" and m[1] == winner]
        kind = loss_type([100 - v for v in d["wc"]] if win else d["wc"], barons)
        if win:
            theirs[kind] += 1
            continue
        drop = first_to_watch(d["swings"])
        ours[kind].append({"id": number, "drop": f"{drop['title']} at {clock(drop['start'])}" if drop else None})
    n, k = sum(map(len, ours.values())), sum(theirs.values())
    return [{"title": t, "text": about, "count": len(ours[key]), "share": round(100 * len(ours[key]) / max(1, n)), "theirs": round(100 * theirs[key] / max(1, k)),
             "clear": clear(len(ours[key]), n, theirs[key], k), "games": ours[key][::-1]} for key, (t, about) in LOSSES.items()]


def place(x: float, y: float, there: bool) -> str:
    """Where one player is, with our base at the bottom left. Near the pit comes first, whatever lane that is in."""
    z = "pit" if there else zone(x, y)
    home = x + y < 14900
    return "theirs" if z == "base" and not home else ("ours" if home else "theirs") if z == "jungle" else z


def setups(g: dict, us: int) -> list[dict]:
    """Every dragon and Baron: where our five stood, as if we were blue, who was near the pit, and whether we took it."""
    out, mine = [], 100 if us == 0 else 200
    for t, team, kind in g["monsters"]:
        m = int((t - 15) // 60)
        if kind not in ("DRAGON", "BARON_NASHOR") or not 0 <= m < len(g["frames"]):
            continue
        f, (x0, y0) = g["frames"][m], PITS[kind]
        spots = []
        for i in range(us, us + 5):
            x, y = f[i][:2]
            if x is not None and us:  # mirrored around the pit, which swaps the bases and keeps the pit where it is
                x, y = x0 - (y - y0), y0 - (x - x0)
            spots.append((x, y))
        there = [near(f[i], PITS[kind]) for i in range(us, us + 5)]
        out.append({"kind": kind, "spots": spots, "there": there, "gap": sum(there) - sum(near(f[i], PITS[kind]) for i in range(5 - us, 10 - us)), "took": team == mine,
                    "places": [place(*s, near_) for s, near_ in zip(spots, there) if s[0] is not None]})
    return out


def summary(found: list[dict]) -> dict:
    """How many of the five are in each place on average, each role's share of the time at the pit, and who took it."""
    n, seen = len(found), Counter(p for o in found for p in o["places"])
    took = {}
    for name, fits in (("more", lambda v: v > 0), ("same", lambda v: v == 0), ("fewer", lambda v: v < 0)):
        got = [o["took"] for o in found if fits(o["gap"])]
        took[name] = {"n": len(got), "took": round(100 * sum(got) / len(got)) if got else None}
    share = [round(100 * sum(o["there"][i] for o in found) / max(1, n)) for i in range(5)]
    return {"n": n, "places": {p: round(seen[p] / max(1, n), 1) for p in PLACES}, "there": dict(zip(ROLES, share)), "took": took}


def by_kind(found: list[dict]) -> dict:
    return {k: summary([o for o in found if o["kind"] == k]) for k in ("DRAGON", "BARON_NASHOR")}


def setup_data(prepared: list[dict], pro: dict) -> list[dict]:
    us = by_kind([o for d in prepared for o in setups(d["g"], d["us"])])
    return [{"name": name, "us": us[k], "pro": pro[k]} for k, name in (("DRAGON", "Dragon"), ("BARON_NASHOR", "Baron"))]


def sessions(prepared: list[dict]) -> list[list[int]]:
    """Runs of games (places in `prepared`, oldest first) with less than three hours from the end of one to the start of the next."""
    out: list[list[int]] = []
    end = float("-inf")
    for i, d in enumerate(prepared):
        if d["info"]["date"] - end >= HOURS * 3_600_000:
            out.append([])
        out[-1].append(i)
        end = d["info"]["date"] + d["info"]["minutes"] * 60_000
    return out


def team_numbers(d: dict) -> dict[str, float]:
    m, cs = d["m"], [v for *_, v in rows(d["g"], "cs15")]
    out = {"alone": m["our_alone"]}
    if cs:
        out["cs15"] = sum(cs) / len(cs)
    if "our_deaths15" in m:
        out["deaths15"] = m["our_deaths15"]
    if m["objectives"]:
        out["there"] = sum(o["near_us"] for o in m["objectives"]) / len(m["objectives"])
    return out


def kept(counts: Counter, n: int) -> list[tuple]:
    return [(k, c) for k, c in counts.most_common() if c >= 2 and c > n / 2]


def recap(run: list[int], prepared: list[dict], pages: list[dict], nums: list[dict], habit: str | None) -> dict:
    """One session. `pages` is what the page shows for each game, so the advice is the same as in the game reports."""
    n, games = len(run), [pages[i] for i in run]
    habits = kept(Counter(h["label"] for g in games for h in g["habits"] if h["shade"] < 0), n)
    said = kept(Counter((p["name"], w["title"].removeprefix("Next step: ").capitalize()) for g in games for p in g["players"] if p["name"] != "Sub" for w in p["work"]), n)
    better = []
    for k, (label, f, sign) in BETTER.items():
        now, before = ([x[k] for x in part if k in x] for part in ([nums[i] for i in run], nums[:run[0]]))
        if len(now) >= 2 and len(before) >= 10 and sign * (np.mean(now) - np.mean(before)) >= 0.5 * np.std(before, ddof=1) > 0:
            better.append({"label": label, "now": f.format(np.mean(now)), "usual": f.format(np.mean(before))})
    drops = [(x["move"], i, x) for i in run for x in prepared[i]["swings"] if x["move"] < 0 and not x.get("last")]
    drops.sort(key=lambda x: x[0])
    firsts = [d for j, d in enumerate(drops) if d[1] not in {e[1] for e in drops[:j]}]
    chosen = (firsts + [d for d in drops if not any(d is e for e in firsts)] if n < 3 else firsts)[:3]
    goal = [np.mean([v for *_, v in r]) for i in run if habit and (r := rows(prepared[i]["g"], habit))]
    start = dt.datetime.fromtimestamp(prepared[run[0]]["info"]["date"] / 1000)
    return {"when": games[0]["when"], "from": f"{start:%H:%M}", "ids": [g["id"] for g in games], "wins": sum(g["win"] for g in games), "habits": [{"label": a, "count": c} for a, c in habits],
            "players": [{"name": a, "title": t, "count": c} for (a, t), c in said], "better": better, "goal": float(np.mean(goal)) if goal else None,
            "watch": [{"id": pages[i]["id"], "swing": next(j for j, y in enumerate(prepared[i]["swings"]) if y is x), "at": clock(x["start"]), "title": x["title"], "before": round(x["before"]), "after": round(x["after"])} for _, i, x in chosen]}


def last_week(prepared: list[dict]) -> tuple[list[int], list[int]]:
    """The games of the seven days up to the newest one, and those of the seven days before that."""
    if not prepared:
        return [], []
    days = [dt.datetime.fromtimestamp(d["info"]["date"] / 1000).date() for d in prepared]
    ago = [(days[-1] - x).days for x in days]
    return [i for i, a in enumerate(ago) if a < 7], [i for i, a in enumerate(ago) if 7 <= a < 14]


def week_data(prepared: list[dict], pages: list[dict], nums: list[dict], practice: dict | None) -> dict | None:
    """The weekly check-in: about the team only, because it is made to be pasted in the group chat."""
    now, before = last_week(prepared)
    if not now:
        return None
    r = recap(now, prepared, pages, nums, practice["habit"] if practice else None)
    return {"from": pages[now[0]]["when"], "to": pages[now[-1]]["when"], "games": len(now), "wins": r["wins"], "before": {"games": len(before), "wins": sum(pages[i]["win"] for i in before)},
            "goal": practice["format"].format(r["goal"]) if practice and r["goal"] is not None else None, "habit": next(iter(r["habits"]), None), "better": next((b for b in r["better"] if not (practice and b["label"] == BETTER.get(practice["habit"], ("",))[0])), None), "watch": next(iter(r["watch"]), None)}


def collect(prepared: list[dict], pages: list[dict], pro: dict | None, practice: dict | None) -> dict:
    nums = [team_numbers(d) for d in prepared]
    past = [recap(r, prepared, pages, nums, practice["habit"] if practice else None) for r in sessions(prepared)][::-1]
    for s in past:
        s["goal"] = practice["format"].format(s["goal"]) if s["goal"] is not None else None
    return {"losses": how_we_lose(prepared), "setups": setup_data(prepared, pro) if pro else [], "sessions": past, "week": week_data(prepared, pages, nums, practice)}
