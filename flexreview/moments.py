"""What happened in one game and what mattered: the swings, the story behind each, and each player's line.

Nothing here is a matter of taste:
  swings  a run of minutes in which the win chance kept moving one way; the biggest ones are shown
  habits  right = at least as good as the typical pro team that won; wrong = as bad as the typical one that lost
          (always us against the other team in the same game, because Gold games have far more kills than pro games)
"""

from __future__ import annotations

from collections import Counter

from flexreview.measure import MEASURES, alone

MIN_MOVE = 4.0  # points of win chance; smaller runs are not worth a replay
LANE_START = 5  # the swing to watch first starts from this minute, unless there is none
NAMES = {"DRAGON": "dragon", "BARON_NASHOR": "Baron", "RIFTHERALD": "Rift Herald", "HORDE": "Void Grubs"}


def clock(t: float) -> str:
    return f"{int(t) // 60}:{int(t) % 60:02d}"



def moments(g: dict, wc: list[float]) -> list[dict]:
    """Split the game into runs of minutes where the win chance kept moving the same way (at most 4 minutes each)."""
    runs: list[list[int]] = []
    for m in range(3, len(wc)):
        step = wc[m] - wc[m - 1]
        if abs(step) < 1.0:
            continue
        last = runs[-1] if runs else None
        if last and last[1] == m - 1 and (wc[last[1]] - wc[last[0]]) * step > 0 and m - last[0] <= 4:
            last[1] = m
        else:
            runs.append([m - 1, m])
    return [{"from": a, "to": b, "move": wc[b] - wc[a], "before": wc[a], "after": wc[b]} for a, b in runs if abs(wc[b] - wc[a]) >= MIN_MOVE]



def join(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def describe(g: dict, mo: dict, blue: bool, champs: list[str], pro_map: dict, objectives: list[dict]) -> dict:
    """A title, who died and what it cost, and what pro teams do from the same spot. Only things in the data."""
    us, them, mine = (0, 5, 100) if blue else (5, 0, 200)
    lo, hi, good = mo["from"] * 60, mo["to"] * 60, mo["move"] > 0
    kills = [k for k in g["kills"] if lo < k[0] <= hi]
    lost = sum(us < k[2] <= us + 5 for k in kills)
    fight = f"{len(kills) - lost}\u00a0for\u00a0{lost}"
    c = Counter(NAMES[m[2]] for m in g["monsters"] if lo < m[0] <= hi and m[2] in NAMES and (m[1] == mine) == good)
    towers = sum((t[1] == mine) == good for t in g["towers"] if lo < t[0] <= hi)
    prize = [x for x in NAMES.values() if x in c]
    prize = sorted(prize, key=lambda x: x != "Baron") + ([f"{towers} towers" if towers > 1 else "a tower"] if towers else [])
    if prize:
        title = ("Took " if good else "Lost ") + join(prize)
    elif len(kills) != 2 * lost:
        title = f"{'Won' if len(kills) > 2 * lost else 'Lost'} the fighting {fight}"
    else:
        title = "Pulled ahead in gold" if good else "Fell behind in gold"

    same = sorted((o for o in objectives if lo < o["min"] * 60 <= hi and o["ours"] == good), key=lambda o: o["kind"] != "BARON_NASHOR")
    o = same[0] if same else None
    t = o["min"] * 60 if o else None
    side = them if good else us
    dead = [k for k in kills if side < k[2] <= side + 5]
    if o:
        dead = [k for k in g["kills"] if t - 70 <= k[0] < t and side < k[2] <= side + 5] or dead
    story, pro, start, snap = [], "", None, None
    if dead:
        who = list(dict.fromkeys(champs[k[2] - 1] for k in dead))
        a, b = clock(dead[0][0]), clock(dead[-1][0])
        if len(dead) == 1:
            story.append(f"{who[0]} died at {a}{', caught alone' if alone(g, dead[0], side) else ''}.")
        elif len(dead) == len(who) == 2:
            story.append(f"{who[0]} died at {a}, {who[1]} at {b}.")
        else:
            again = f" {len(dead)} times" if len(dead) > len(who) else ""
            story.append(f"{'All five' if len(who) == 5 else join(who)} died{again} between {a} and {b}.")
    if o:
        what, stats = NAMES[o["kind"]], pro_map["objectives"][o["kind"]]
        story.insert(0 if dead and dead[0][0] > t else len(story), f"{'You' if good else 'They'} took {what} at {clock(t)}.")
        early = [k for k in g["kills"] if t - 60 <= k[0] < t - 5]
        if early:  # someone was already dead, so a head count would mislead: show the map before the first death
            took = stats["lost_a_player_just_before"]["took"]
            if o["lost_us"] and not o["lost_them"]:
                pro = f"Pro teams that lose a player just before {what} take it {took:.0f}% of the time."
            elif o["lost_them"] and not o["lost_us"]:
                pro = f"Pro teams that get a kill just before {what} take it {100 - took:.0f}% of the time."
            snap = int(early[0][0] // 60)
        else:
            gap = o["near_us"] - o["near_them"]
            pro = f"You had {o['near_us']} near {what} to their {o['near_them']}."
            if gap:
                ahead = stats["players_ahead_near_pit"][str(min(3, abs(gap)))]["took"]
                pro += f" Pro teams take it {ahead if gap > 0 else 100 - ahead:.0f}% of the time from there."
            snap = int((t - 15) // 60)  # the same snapshot the head count uses
        start = t - 60
    start = max(lo - 45, min(x for x in (start, dead[0][0] - 20 if dead else None, float(hi)) if x is not None))
    if snap is None:
        snap = min(len(g["frames"]) - 1, max(0, round((start + 20) / 60)))
    return {**mo, "title": title, "fight": fight if kills else "", "story": " ".join(story), "pro": pro, "start": start, "snap": snap,
            "star": dead[0][2] - 1 if dead else None}


def last_fight(g: dict, wc: list[float], blue: bool, win: bool) -> dict | None:
    """The fight that ended the game, if the losing side lost three or more in its last two minutes. The win chance is only read
    once a minute, so it misses this. It runs to the result itself: 0 or 100."""
    loser, end = 0 if blue != win else 5, g["info"]["minutes"] * 60
    dead = [k for k in g["kills"] if loser < k[2] <= loser + 5 and k[0] > end - 120]
    if len(dead) < 3:
        return None
    a = min(int(dead[0][0] // 60), len(wc) - 2)
    after = 100.0 if win else 0.0
    return {"from": a, "to": len(wc) - 1, "move": after - wc[a], "before": wc[a], "after": after}


def name_last(x: dict, g: dict, blue: bool) -> dict:
    """Put the last fight in words: the title is the fight, and the story says how the game ended."""
    us, end, good = 0 if blue else 5, g["info"]["minutes"] * 60, x["move"] > 0
    kills = [k for k in g["kills"] if k[0] > x["from"] * 60]
    lost = sum(us < k[2] <= us + 5 for k in kills)
    return {**x, "title": f"{'Won' if good else 'Lost'} the last fight {len(kills) - lost}\u00a0for\u00a0{lost}", "story": f"{x['story']} {'You' if good else 'They'} ended the game at {clock(end)}.", "last": True}


def pick(found: list[dict], count: int = 5) -> list[dict]:
    """The biggest swings, with at least one each way, in game order."""
    size = sorted(found, key=lambda x: -abs(x["move"]))
    lead = [x for x in (next((x for x in size if x["move"] < 0), None), next((x for x in size if x["move"] > 0), None)) if x]
    late = first_to_watch(found)
    lead += [late] if late and not any(late is x for x in lead) else []
    chosen = (lead + [x for x in size if not any(x is y for y in lead)])[:max(count, len(lead))]
    return sorted(chosen, key=lambda x: x["from"])


def first_to_watch(found: list[dict]) -> dict | None:
    """The swing that cost the most, leaving out the first minutes of lane when there is anything later."""
    bad = [x for x in found if x["move"] < 0 and not x.get("last")]  # every loss ends at 0, so the last fight isn't a fair comparison
    return min([x for x in bad if x["to"] > LANE_START] or bad, key=lambda x: x["move"], default=None)


def verdict(key: str, v: float, typical: dict) -> str:
    s = 1 if MEASURES[key][1] else -1
    return "right" if s * v >= s * typical[key]["winners"] else "wrong" if s * v <= s * typical[key]["losers"] else "between"


def player_lines(g: dict, blue: bool) -> list[dict]:
    """Kills, deaths, assists, share of the team's kills, CS and gold against the lane opponent at 15, times caught alone."""
    us, them = (0, 5) if blue else (5, 0)
    ours = [k for k in g["kills"] if us < k[1] <= us + 5]
    out = []
    for i in range(5):
        me = us + i + 1
        kills, helped = sum(k[1] == me for k in ours), sum(me in k[3] for k in ours)
        mine = [k for k in g["kills"] if k[2] == me]
        row = {"kills": kills, "deaths": len(mine), "assists": helped, "share": 100 * (kills + helped) / max(1, len(ours)),
               "alone": sum(alone(g, k, us) for k in mine), "gold15": None, "cs15": None}
        if len(g["frames"]) > 15:
            a, b = g["frames"][15][us + i], g["frames"][15][them + i]
            row.update(gold15=a[2] - b[2], cs15=a[4] - b[4])
        out.append(row)
    return out


WARN = 3  # deaths in a row with no kill or assist in between before the page shows a tilt warning


def death_runs(g: dict, player: int) -> dict:
    """Every death of one player (1-10) as [second, how many in a row it makes], and the seconds of their kills and assists, which reset the count."""
    deaths, helped, run = [], [], 0
    for k in sorted(g["kills"], key=lambda k: k[0]):
        if k[2] == player:
            run += 1
            deaths.append([round(k[0]), run])
        elif k[1] == player or player in k[3]:
            run = 0
            helped.append(round(k[0]))
    worst = max((d[1] for d in deaths), default=0)
    end = next((i for i, d in enumerate(deaths) if d[1] == worst), 0)
    return {"deaths": deaths, "helped": helped, "worst": worst, "from": clock(deaths[end - worst + 1][0]) if worst else None, "to": clock(deaths[end][0]) if worst else None, "warn": worst >= WARN}


def score(g: dict, blue: bool) -> list[tuple[str, int, int]]:
    """Kills, towers, dragons and Barons, us and them."""
    us, mine = (0, 100) if blue else (5, 200)
    k = [us < x[1] <= us + 5 for x in g["kills"] if x[1]]
    rows = [("Kills", sum(k), len(k) - sum(k))]
    for label, taken in (("Towers", g["towers"]), ("Dragons", [m for m in g["monsters"] if m[2] == "DRAGON"]),
                         ("Barons", [m for m in g["monsters"] if m[2] == "BARON_NASHOR"])):
        n = sum(x[1] == mine for x in taken)
        rows.append((label, n, len(taken) - n))
    return rows
