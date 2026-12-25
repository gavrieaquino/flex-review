"""Compare the stack's flex games with what goes with winning in pro games, and rank what costs the most.

The list of habits below is fixed before looking at the stack's games. For each one:
    cost = how far below even the stack is on it, times how much it goes with winning in pro games.
Costs overlap (a lost first tower is also lost gold), so they rank habits; they don't add up.

Run:  .venv/Scripts/python.exe -m flexreview.stack_report      writes reports/private/stack_report.md (ignored by git)
"""

from __future__ import annotations

import datetime as dt
import json
import math

import numpy as np

from flexreview.measure import measure
from flexreview.paths import ROOT
from flexreview.timeline import ROLES, read

YES_NO = ("firstdragon", "firstherald", "firsttower", "firstmidtower", "firsttothreetowers", "firstbaron")
HABITS = 5 + 2 + len(YES_NO)  # lanes, deaths and grubs, firsts
ROLE_NAMES = {"top": "Top", "jng": "Jungle", "mid": "Mid", "bot": "Bot", "sup": "Support"}


def slope(win_pct: float) -> float:
    return math.log(win_pct / (100 - win_pct))


def interval(x: list[float], seed: int = 20261223) -> tuple[float, float]:
    """95% bootstrap interval of the mean."""
    a = np.array(x, dtype=float)
    boot = a[np.random.default_rng(seed).integers(0, len(a), (20000, len(a)))].mean(1)
    return float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))


def chance(x: list[float], seed: int = 20261223) -> float:
    """How often luck alone would put the mean this far from even, either way (random sign flips)."""
    a = np.array(x, dtype=float)
    flips = np.random.default_rng(seed).choice(np.array([-1.0, 1.0]), (40000, len(a)))
    return float((np.sum(np.abs((flips * a).mean(1)) >= abs(a.mean()) - 1e-12) + 1) / 40001)


def habits(ms: list[dict], pro: dict) -> list[dict]:
    """Every habit's value per game in 'log-odds of winning', using the pro weights; negative means it hurts."""
    rows = []

    def add(name: str, detail: str, values: list[float]) -> None:
        if len(values) >= 10:
            lo, hi = interval(values)
            strict = chance(values) * HABITS < 0.05  # 13 habits are checked at once, so luck gets 13 chances
            z = float(np.mean(values))
            rows.append({"name": name, "detail": detail, "n": len(values), "cost": 50 - 100 / (1 + math.exp(-z)),
                         "clear": strict and z < 0, "likely": hi < 0, "good": strict and z > 0, "likely_good": lo > 0})

    lv = pro["levers"]
    for i, r in enumerate(ROLES):
        v = [m[f"gold15_{r}"] for m in ms if "gold15" in m]
        if v:
            w = slope(pro["roles"]["check"][r]["win"]) / 500
            add(f"{ROLE_NAMES[r]} gold at 15 minutes", f"{np.mean(v):+,.0f} gold against their lane opponent", [x * w for x in v])
    v = [m["deaths15"] for m in ms if "deaths15" in m]
    if v:
        own = np.mean([m["our_deaths15"] for m in ms if "our_deaths15" in m])
        add("Deaths before 15 minutes", f"{own:.1f} a game, {np.mean(v):+.1f} against the other team",
            [-x / 2 * slope(lv["deaths15"]["check"]["win"]) for x in v])
    v = [m["grubs"] for m in ms]
    add("Void Grubs", f"{np.mean(v):+.1f} a game against the other team", [x / 3 * slope(lv["grubs"]["check"]["win"]) for x in v])
    for k in YES_NO:
        got = [m[k] for m in ms if m.get(k) is not None]
        if got:
            w = slope(lv[k]["check"]["win"])
            add(lv[k]["label"], f"you got it in {100 * np.mean(got):.0f}% of games", [w if x else -w for x in got])
    return sorted(rows, key=lambda r: -r["cost"])


def table(rows: list[list[str]], head: list[str]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(r) + " |" for r in rows), ""]


def report(games: list[dict], pro: dict, pro_map: dict) -> str:
    ms = [measure(g, g["info"]["blue"]) for g in games]
    wins = [g["info"]["win"] for g in games]
    day = [dt.datetime.fromtimestamp(g["info"]["date"] / 1000, dt.UTC).date().isoformat() for g in games]
    hs = habits(ms, pro)
    subs = sum(g["info"].get("together", 5) < 5 for g in games)
    out = [f"# Your last {len(games)} flex games together", "", *([f"{subs} of them had four of you and a sub.", ""] if subs else []),
           f"{sum(wins)} wins, {len(wins) - sum(wins)} losses, {min(day)} to {max(day)}.", "",
           "## What costs you most", ""]
    top = [h for h in hs if h["clear"]][:3]
    if top:
        out += [f"{i}. **{h['name']}**: {h['detail']}." for i, h in enumerate(top, 1)]
        out += ["", "These are below even by more than luck should explain, and they go with losing in pro games. Start with the first one only.", ""]
    else:
        out += ["Nothing passes the strict test yet, which allows for checking 13 habits at once.", ""]
        likely = [h for h in hs if h["likely"]][:3]
        if likely:
            out += ["Worth watching, strongest first:", "", *(f"- **{h['name']}**: {h['detail']}." for h in likely), ""]
    out += ["## Every habit checked", "", "Cost is in win-chance points, using pro games as the yardstick. They overlap, so don't add them up.", ""]
    out += table([[h["name"], h["detail"], f"{h['cost']:+.1f}", "clearly costs you" if h["clear"] else "a clear strength" if h["good"] else "likely costs you" if h["likely"] else "likely a strength" if h["likely_good"] else "not clear"]
                  for h in hs], ["Habit", "You", "Cost", "Verdict"])
    out += ["## Holding a lead at 15 minutes", ""]
    rows = []
    for b in pro["leads"]["golddiffat15"]:
        x = [(m["gold15"], w) for m, w in zip(ms, wins) if "gold15" in m and b["from"] <= abs(m["gold15"]) < b["to"]]
        ahead, behind = [w for g, w in x if g > 0], [w for g, w in x if g < 0]
        size = f"{b['from']:,}+" if b["to"] > 90000 else f"{b['from']:,} to {b['to']:,}"
        rows.append([size, f"{b['held']:.0f}%", f"{sum(ahead)} of {len(ahead)}", f"{sum(behind)} of {len(behind)}"])
    out += table(rows, ["Gold lead", "Pro teams ahead win", "You won when ahead", "You won when behind"])
    out += ["## Around dragon and Baron", ""]
    obs = [o for m in ms for o in m["objectives"]]
    rows = []
    for kind, label in (("DRAGON", "Dragon"), ("BARON_NASHOR", "Baron")):
        o, p = [x for x in obs if x["kind"] == kind], pro_map["objectives"][kind]
        if o:
            short = [x for x in o if x["lost_us"] and not x["lost_them"]]
            rows.append([label, f"{sum(x['ours'] for x in o)} of {len(o)}",
                         f"{np.mean([x['near_us'] for x in o]):.1f} of you, {np.mean([x['near_them'] for x in o]):.1f} of them",
                         f"{len(short)} times, and you still took {sum(x['ours'] for x in short)}",
                         f"{p['lost_a_player_just_before']['took']:.0f}%"])
    out += table(rows, ["Objective", "You took", "Players near the pit beforehand", "Only you lost someone in the minute before",
                        "Pro teams take it after that"])
    s = [m["swap"] for m in ms]
    done = [x for x in s if x is not None]
    mid = f"usually around minute {np.median(done):.0f}" if done else "never"
    swap = (f"You made the swap in {len(done)} of {len(s)} games, {mid}. Pro teams do it in {pro_map['swap']['swapped']:.0f}% of "
            f"games, half of them by minute {pro_map['swap']['minute_quartiles'][2]:.0f}.")
    out += ["## Moving bot lane to mid", "", swap, "",
            "## How far to trust this", "",
            f"- {len(games)} games is a small sample. \"Clearly\" passes a test that allows for checking 13 habits at once. \"Likely\" passes only the ordinary 95% test.",
            "- The weights come from pro games. Gold games punish mistakes less, so treat the order as a guide.",
            "- These habits go with winning. That doesn't prove that fixing one wins games, so check your next 20 games.", ""]
    return "\n".join(out)


def main() -> None:
    files = sorted((ROOT / "data" / "stack").glob("*.json.gz"))
    if len(files) < 10:
        raise SystemExit(f"{len(files)} games found; run python -m flexreview.pull_stack first (10 or more needed)")
    pro = json.loads((ROOT / "reports" / "results" / "pro_levers.json").read_text(encoding="utf-8"))
    pro_map = json.loads((ROOT / "reports" / "results" / "pro_map.json").read_text(encoding="utf-8"))
    games = [read(f) for f in files]
    full = [g for g in games if g["info"].get("together", 5) == 5]
    out = ROOT / "reports" / "private"
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("stack_report.md", games), ("stack_report_full_roster.md", full)):
        if len(rows) >= 10:
            (out / name).write_text(report(rows, pro, pro_map), encoding="utf-8")
            print(f"wrote {out / name}")


if __name__ == "__main__":
    main()
