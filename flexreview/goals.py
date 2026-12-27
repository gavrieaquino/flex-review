"""Our own goals: a player picks up to three things, and every new game marks each one hit or missed. Rules: docs/plans/goals.md.

Run:  .venv/Scripts/python.exe -m flexreview.goals options NAME        up to three goals that fit this player
      .venv/Scripts/python.exe -m flexreview.goals start NAME GOAL     freezes the line and the old rate (only after they agree to have it shown)
      .venv/Scripts/python.exe -m flexreview.goals stop NAME GOAL      ends one, its past results stay
      .venv/Scripts/python.exe -m flexreview.goals                     how each goal is going
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from collections import Counter
from math import comb

from flexreview import practice
from flexreview.paths import ROOT
from flexreview.players import FEWER, numbers
from flexreview.poster import ROLE_NAMES
from flexreview.timeline import ROLES

FILE = ROOT / "data" / "goals.json"
GAMES, BASE, NEED, OFTEN, RANGE = 10, 30, 15, 0.4, (0.2, 0.55)
MOST = 3  # goals at once
LUCK = 0.05 / MOST  # the 5% is shared by the three a player may have, however many they run
# steps between lines, the goal in words, the result in words, something to try
GOALS = {
    "cs15": (5, "At least {} CS by minute 15", "{} CS by minute 15", "Push the wave in before you leave lane, and take a camp or wave on the way back."),
    "deaths15": (1, "At most {} before minute 15", "{} before minute 15", "Back off sooner when their jungler isn't showing."),
    "alone": (1, "Caught alone at most {}", "caught alone {}", "Before you go past your last ward, check that someone can reach you."),
    "setup": (10, "There before at least {}% of dragons and Barons", "there before {}% of them", "Finish your wave and start walking about a minute before it spawns."),
    "pinks": (1, "Buy at least {}", "bought {}", "Buy one each time you go back."),
}
STATS = {"cs15": "CS at 15", "deaths15": "Early deaths", "alone": "Times caught alone", "setup": "There before dragon or Baron", "pinks": "Control wards"}  # as the page names them
UNITS = {"deaths15": "death", "alone": "time", "pinks": "control ward"}


def words(goal: str, value: float, result: bool = False) -> str:
    n = f"{value:.0f}"
    if goal in UNITS:
        n += f" {UNITS[goal]}{'' if n == '1' else 's'}"
    if goal in FEWER and n.startswith("0 "):
        return {"deaths15": "no deaths before minute 15" if result else "No deaths before minute 15", "alone": "never caught alone" if result else "Never caught alone"}[goal]
    return GOALS[goal][2 if result else 1].format(n)


def hit(goal: str, value: float, line: float) -> bool:
    return round(value) <= line if goal in FEWER else round(value) >= line


def seats(games: list[dict], name: str) -> list[int]:
    return [r for g in games for r, (n, ok) in enumerate(zip(g["info"]["names"], g["info"]["roster"])) if ok and n == name]


def values(games: list[dict], name: str, seat: int, goal: str) -> list[tuple[float, float]]:
    """(date, value) for each game this player had in this role, oldest first, where the goal can be measured."""
    out = []
    for g in games:
        info = g["info"]
        if info["roster"][seat] and info["names"][seat] == name:
            a = numbers(g, info.get("stats"), seat + (0 if info["blue"] else 5))
            if goal in a:
                out.append((info["date"], float(a[goal])))
    return out


def line_for(goal: str, past: list[float]) -> tuple[float, int] | None:
    """The line reached closest to 4 in 10 times, the harder one if two are as close, and how often it was reached."""
    step = GOALS[goal][0]
    lines = range(0, int(max(past)) + step, step)
    got = [(abs(round(10 * n - 10 * OFTEN * len(past))), n, x) for x in lines if RANGE[0] <= (n := sum(hit(goal, v, x) for v in past)) / len(past) <= RANGE[1]]
    if not got:
        return None
    _, n, x = min(got)
    return float(x), n


def offer(games: list[dict], name: str, pros: dict) -> list[dict]:
    """Up to three goals, the furthest behind the average pro first."""
    where = Counter(seats(games, name))
    if not where:
        return []
    seat, found = where.most_common(1)[0][0], []
    for goal in GOALS:
        past = [v for _, v in values(games, name, seat, goal)][-BASE:]
        if len(past) < NEED or (goal == "cs15" and ROLES[seat] == "sup"):
            continue
        pro, line = pros[ROLES[seat]], line_for(goal, past)
        behind = (1 if goal in FEWER else -1) * (sum(past) / len(past) - pro["mean"][goal]) / max(pro["sd"][goal], 1e-6)
        if line and behind > 0:
            found.append({"goal": goal, "line": line[0], "before": [line[1], len(past)], "seat": seat, "behind": round(behind, 2), "title": words(goal, line[0])})
    return sorted(found, key=lambda x: -x["behind"])[:3]


def chance(hits: int, n: int, before: list[int]) -> float:
    """How often luck alone would give at least this many hits (Fisher's exact test, one side)."""
    old, m = before
    total = hits + old
    return sum(comb(n, k) * comb(m, total - k) for k in range(hits, min(n, total) + 1) if total - k <= m) / comb(n + m, total)


def loop_end(rule: dict | None, games: list[dict]) -> tuple[float, int]:
    """When the team's practice loop played its last game, and how many are left. `games` are oldest first. No loop: it ended long ago."""
    if not rule:
        return 0, 0
    played = [g["info"]["date"] for g in games if g["info"]["date"] >= rule["started"] and practice.rows(g, rule["habit"])][:rule["practice_games"]]
    left = rule["practice_games"] - len(played)
    return (float("inf"), left) if left else (played[-1], 0)


def follow(goal: dict, games: list[dict], until: float = float("inf")) -> dict:
    """One goal as the page shows it. `until` is when the player's next goal of the same kind started."""
    ended, left = loop_end(goal["loop"], games)
    numbered = {g["info"]["date"]: i for i, g in enumerate(games, 1)}
    after, until = max(goal["started"], ended), min(until, goal.get("stopped", float("inf")))
    done = [{"id": numbered[d], "hit": hit(goal["goal"], v, goal["line"]), "text": words(goal["goal"], v, True)}
            for d, v in values(games, goal["name"], goal["seat"], goal["goal"]) if after < d < until][:GAMES]
    hits, verdict = sum(x["hit"] for x in done), None
    if len(done) == GAMES:
        clear = chance(hits, GAMES, goal["before"]) < LUCK
        verdict = " ".join(["Clearly more often than before." if clear else "The change could be luck.", "Time to raise it." if hits >= 7 else "Keep going with it." if hits >= 4 else "Make it easier, or pick another."])
    return {"key": goal["goal"], "title": words(goal["goal"], goal["line"]), "tip": GOALS[goal["goal"]][3], "stat": STATS[goal["goal"]], "role": ROLE_NAMES[goal["seat"]], "of": GAMES, "done": done, "before": goal["before"], "waiting": left, "verdict": verdict}


def by_player(saved: list[dict], games: list[dict]) -> dict[str, list[dict]]:
    """Every goal of each player, oldest first. `now` marks the ones still theirs: the newest of its kind, and not stopped."""
    order, out = sorted(games, key=lambda g: g["info"]["date"]), {}
    for name in dict.fromkeys(g["name"] for g in saved):
        mine = sorted((g for g in saved if g["name"] == name), key=lambda g: g["started"])
        out[name] = []
        for i, g in enumerate(mine):
            until = next((n["started"] for n in mine[i + 1:] if n["goal"] == g["goal"]), float("inf"))
            out[name].append({**follow(g, order, until), "now": until == float("inf") and "stopped" not in g})
    return out


def newest(saved: list[dict], name: str, goal: str) -> dict | None:
    return max((g for g in saved if g["name"] == name and g["goal"] == goal), key=lambda g: g["started"], default=None)


def refusal(now: list[dict], goal: str) -> str | None:
    """Why this goal can't start next to the ones a player has now."""
    same = next((g for g in now if g["key"] == goal), None)
    if same and same["done"] and not same["verdict"]:
        return f"{same['title']} is still running ({len(same['done'])} of {GAMES} games). Finish it first."
    if not same and len(now) >= MOST:
        return f"{MOST} goals is the most at once. Stop one first: {', '.join(g['key'] for g in now)}"
    return None


def replaced(saved: list[dict], new: dict, unplayed: bool) -> list[dict]:
    """The new goal added. An older one of the same kind with no games yet is dropped, so changing your mind leaves nothing behind."""
    last = newest(saved, new["name"], new["goal"])
    return [*(g for g in saved if not (unplayed and g is last)), new]


def read_all() -> list[dict]:
    return json.loads(FILE.read_text(encoding="utf-8"))["goals"] if FILE.exists() else []


def save(saved: list[dict]) -> None:
    FILE.write_text(json.dumps({"goals": saved}, indent=1), encoding="utf-8")


def main() -> None:
    games, args = practice.stack_games(), sys.argv[1:]
    if not args:
        for name, goals in by_player(read_all(), games).items():
            for g in (g for g in goals if g["now"]):
                print(f"{name}: {g['title']}. " + (f"Starts in {g['waiting']} team games." if g["waiting"] else f"Hit {sum(x['hit'] for x in g['done'])} of {len(g['done'])}, before {g['before'][0]} of {g['before'][1]}. {g['verdict'] or ''}"))
        return
    if len(args) != {"options": 2, "start": 3, "stop": 3}.get(args[0]):
        raise SystemExit(__doc__)
    saved = read_all()
    now = [g for g in by_player(saved, games).get(args[1], []) if g["now"]]
    if args[0] == "stop":
        if args[2] not in {g["key"] for g in now}:
            raise SystemExit(f"Not a goal {args[1]} has now: {', '.join(g['key'] for g in now) or 'none'}")
        newest(saved, args[1], args[2])["stopped"] = dt.datetime.now().timestamp() * 1000
        save(saved)
        print(f"{args[1]}: stopped {args[2]}")
        return
    pros = json.loads((ROOT / "reports" / "results" / "pro_benchmarks.json").read_text(encoding="utf-8"))["players"]
    found = offer(games, args[1], pros)
    if args[0] == "options":
        for x in found:
            print(f"{x['goal']}: {x['title']} (as {ROLE_NAMES[x['seat']]}, reached in {x['before'][0]} of the last {x['before'][1]})")
        print("" if found else "No goal fits. Check the name, or play more games in one role.")
        return
    pick = next((x for x in found if x["goal"] == args[2]), None)
    if not pick:
        raise SystemExit(f"Not one of the goals offered: {', '.join(x['goal'] for x in found) or 'none'}")
    if why := refusal(now, args[2]):
        raise SystemExit(why)
    rule = json.loads(practice.RULE.read_text(encoding="utf-8")) if practice.RULE.exists() else None
    loop = {k: rule[k] for k in ("habit", "started", "practice_games")} if rule and loop_end(rule, games)[1] else None
    new = {"name": args[1], **{k: pick[k] for k in ("goal", "line", "seat", "before")}, "started": dt.datetime.now().timestamp() * 1000, "loop": loop}
    save(replaced(saved, new, any(g["key"] == args[2] and not g["done"] for g in now)))
    print(f"{args[1]}: {pick['title']}")


if __name__ == "__main__":
    main()
