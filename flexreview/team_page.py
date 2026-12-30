"""One HTML page for the whole team: the practice goal, the players and every game, with the same numbers as the PDFs.

This file works out the data (its shape is fixed in docs/plans/team_page.md) and puts it into team_page.html. Each game is judged
with only the games played before it, so an old review doesn't change when new games come in. Subs are shown as "Sub", opponents
by champion only, and games by a running number (1 is the oldest) instead of Riot's match ID.

Champion records and mastery points come from the saved games. Draft checks and matchup numbers come from optional files, and only
the ones whose test passed get into the page.

Run:  .venv/Scripts/python.exe -m flexreview.team_page      writes reports/private/flex_review.html
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import math
from collections import Counter
from pathlib import Path

from flexreview import deaths, drafts, goals, patterns, streak, throws, twins
from flexreview.farm import farm
from flexreview.game_report import prepare
from flexreview.moments import clock, death_runs, first_to_watch, player_lines, score, verdict
from flexreview.own_deaths import code, costly
from flexreview.paths import ROOT
from flexreview.players import FEWER, SHORT, arrow_count, game_rows
from flexreview.poster import ROLE_NAMES, Art, headline
from flexreview.practice import current, sentence
from flexreview.replay import replay
from flexreview.research.draft import KNOWN, NEW, key_of, wrong
from flexreview.strengths import strengths
from flexreview.team_summary import COLUMNS, aim, compare, pattern
from flexreview.timeline import ROLES, read

FONTS = "/*FONTS*/"  # where the fonts go
PARTS = {"/*THREE*/": "vendor/three.min.js", "/*FIGURES*/": "figures.js"}  # the 3D library and our figures, as text until they are needed
ASK = "/*ASK*/"  # where the question box goes in, from ask.js
SLOT = "/*DATA*/null"  # where the data goes in the template
FIRSTS = ("firstdragon", "firstherald", "firsttower", "firstmidtower", "firstbaron")
RANGE = ("points", "low", "high", "games")
CHECK_TEXT = {  # each check from draft.wrong: its name, then what to say when it went right and when it went wrong
    "role": ("Role", "Nobody was on a champion outside its usual roles.", "Someone was on a champion outside its usual roles."),
    "damage mix": ("Damage mix", "Our damage was not nearly all one type, going by what these champions usually deal.", "Nearly all our damage was one type, going by what these champions usually deal."),
    "front line": ("Front line", "We had a champion Riot tags as a tank.", "We had no champion Riot tags as a tank."),
    "crowd control": ("Crowd control", "We were not short of abilities that stop someone.", "We had few abilities that stop someone."),
}


def day(t: dt.datetime) -> str:
    return f"{t.day} {t:%B %Y}"


def swing_data(d: dict, x: dict, lead: dict | None) -> dict:
    kills = f" Kills went {x['fight']}." if x is lead and x["fight"] and "fighting" not in x["title"] else ""
    return {"at": clock(x["start"]), "good": x["move"] > 0, "title": x["title"], "story": x["story"] + kills, "pro": x["pro"], "before": round(x["before"]),
            "after": round(x["after"]), "start": round(max(0, x["start"])), "from": x["from"], "to": x["to"]}


def habit_rows(m: dict, typical: dict) -> list[dict]:
    """The team habits table, as in poster.review."""
    rows = []
    if "deaths15" in m:
        rows.append(("deaths15", "Deaths before 15 minutes", f"{m['our_deaths15']}", f"{m['our_deaths15'] - m['deaths15']}", f"{abs(typical['deaths15']['winners']):.0f} fewer than them"))
    rows.append(("alone", "Times caught alone", f"{m['our_alone']}", f"{m['their_alone']}", f"{abs(typical['alone']['winners']):.0f} fewer than them"))
    if "setup" in m:
        a, b = (sum(o[k] for o in m["objectives"]) / len(m["objectives"]) for k in ("near_us", "near_them"))
        rows.append(("setup", "Players there before dragon or Baron", f"{a:.1f}", f"{b:.1f}", f"{typical['setup']['winners']:.1f} more than them"))
    shade = {"right": 1, "between": 0, "wrong": -1}
    return [{"label": t, "us": a, "them": b, "typical": w, "shade": shade[verdict(k, m[k], typical)]} for k, t, a, b, w in rows]


def swap_text(m: dict, pro_map: dict) -> str:
    """The lane swap sentence, as in poster.review."""
    q = pro_map["swap"]["minute_quartiles"]
    swap = f"Bot lane moved to mid at minute {m['swap']}." if m["swap"] else "Bot lane never moved to mid."
    return f"{swap} Most pro teams do it between minutes {q[0]:.0f} and {q[4]:.0f}."


def numbers(row: object, keys: tuple[str, ...] = RANGE) -> dict | None:
    """Only the named numbers, or nothing if one is missing. Nothing else in the file can reach the page."""
    ok = isinstance(row, dict) and all(isinstance(row.get(k), int | float) and math.isfinite(row[k]) for k in keys)
    return {k: round(row[k], 1) for k in keys} if ok else None


def judged(check: str, team: list[str], facts: dict) -> bool:
    """Do the facts know all five champions? If not, the check would be a guess, so it is left out."""
    if check == "role":
        return all(sum(facts["seat"].get(c, {}).values()) >= KNOWN for c in team)
    return all(c in facts["dealt" if check == "damage mix" else "info"] for c in team)


def draft_data(g: dict, us: int, earlier: Counter, tests: dict) -> dict:
    """The draft, top to support: our experience on each champion, the checks that passed their test, and the lane matchups."""
    info = g["info"]
    keys = [key_of(c) for c in info["champs"]]
    ours, theirs = keys[us:us + 5], keys[5 - us:][:5]
    saved = (g.get("draft") or {}).get("players")
    checks, pairs, facts = [], None, tests.get("facts")
    if facts:
        off = wrong(ours, facts)
        checks = [{"label": label, "good": not off[k], "text": bad if off[k] else good} for k, (label, good, bad) in CHECK_TEXT.items() if k in tests["passed"] and judged(k, ours, facts)]
    if tests.get("pairs"):
        pairs = [numbers(tests["pairs"].get(f"{i}|{a}|{b}")) for i, (a, b) in enumerate(zip(ours, theirs))]
    return {"blue": us == 0, "ours": [{"earlier": earlier[info["names"][i], ours[i]] if info["roster"][i] else None, "mastery": saved[us + i][1] if saved else None} for i in range(5)],
            "checks": checks, "matchups": pairs}


def champion_data(name: str, games: list[dict], art: Art, tests: dict) -> list[dict]:
    """Every champion this player had with the team, by role: most games first, then the most recently played."""
    points, blind = tests.get("mastery", {}).get(name, {}), tests.get("blind", {})
    got: dict[tuple[int, str], list] = {}
    for g in sorted(games, key=lambda g: -g["info"]["date"]):
        info = g["info"]
        for i, (n, ok) in enumerate(zip(info["names"], info["roster"])):
            if ok and n == name:
                champ = info["champs"][i + (0 if info["blue"] else 5)]
                got.setdefault((i, key_of(champ)), [champ, []])[1].append(bool(info["win"]))
    out = []
    for (role, key), (champ, wins) in sorted(got.items(), key=lambda x: -len(x[1][1])):
        row = blind.get(f"{role}|{key}")
        cost = numbers(row, ("cost",)) if tests.get("show_cost") else None
        out.append({"champ": art.name(champ), "role": ROLE_NAMES[role], "games": len(wins), "wins": sum(wins), "losses": len(wins) - sum(wins), "mastery": points.get(key),
                    "overall": numbers(row) if tests.get("show_overall") else None, "cost": cost["cost"] if cost else None})
    return out


def cards(people: list[dict]) -> set[str]:
    """The champions the page shows as large cards: everyone's main, and the five each player has played most with the team."""
    out = {p["champ"] for p in people}
    for p in people:
        games: Counter = Counter()
        for c in p["champions"]:
            games[c["champ"]] += c["games"]
        out |= {c for c, _ in games.most_common(5)}
    return out


def farm_data(d: dict, facts: dict | None) -> list[dict | None]:
    """Farm against the usual for our five. CS is read at the last whole minute, gold and damage at the end."""
    fr, us, info = d["g"]["frames"], d["us"], d["info"]
    if not facts or not info.get("stats") or len(fr) < 16:
        return [None] * 5
    m = len(fr) - 2
    return farm([fr[m][us + i][4] for i in range(5)], [fr[-1][us + i][2] for i in range(5)], [info["stats"][us + i]["damage"] for i in range(5)], [key_of(c) for c in info["champs"][us:us + 5]], m, facts)


def game_data(number: int, d: dict, bench: dict, pro_map: dict, levers: dict, draft: dict, facts: dict | None = None) -> dict:
    """One game, from what game_report.prepare worked out."""
    g, info, m, us, champs, lead = d["g"], d["info"], d["m"], d["us"], d["champs"], first_to_watch(d["swings"])
    names = [n if ok else "Sub" for n, ok in zip(info["names"], info["roster"])]
    people, fed = [], farm_data(d, facts)
    for i, (line, p) in enumerate(zip(player_lines(g, us == 0), d["players"])):
        stats = [{**{k: t[k] for k in ("label", "you", "pro", "usual", "shade", "far")}, "at": round(float(t["at"]), 1),
                  "usual_at": None if t["usual_at"] is None else round(float(t["usual_at"]), 1)} for t in p["table"]]
        people.append({"name": names[i], "role": ROLE_NAMES[i], "champ": champs[us + i], "kda": [line["kills"], line["deaths"], line["assists"]], "gold15": line["gold15"],
                       "good": p["good"], "work": [{"title": a, "text": b, "tip": c} for a, b, c in p["work"]], "stats": stats, "farm": fed[i], "tilt": death_runs(g, us + i + 1), "why": costly(g, d["wc"], us, i, champs) if info["roster"][i] else []})
    return {"id": number, "code": code(info["date"]), "win": info["win"], "when": info["when"], "minutes": round(info["minutes"]), "headline": " ".join(headline(info["win"], d["wc"], info["minutes"])),
            "score": [list(row) for row in score(g, us == 0)],
            "team": [{"name": names[i], "role": ROLE_NAMES[i], "champ": champs[us + i], "mine": bool(info["roster"][i])} for i in range(5)], "against": champs[5 - us:][:5],
            "chance": [round(float(v), 1) for v in d["wc"]], "swings": [swing_data(d, x, lead) for x in d["swings"]],
            "first": next((i for i, x in enumerate(d["swings"]) if x is lead), None), "players": people, "habits": habit_rows(m, bench["typical"]),
            "firsts": [{"label": levers["levers"][k]["label"], "us": bool(m[k]), "pro": f"{levers['levers'][k]['check']['win']:.0f}%"} for k in FIRSTS if m.get(k) is not None],
            "swap": swap_text(m, pro_map), "draft": draft, "replay": replay(g, us, info["minutes"] * 60)}


def player_data(games: list[dict], past: list, pros: dict, art: Art, tests: dict) -> list[dict]:
    """The roster, most games first, against the average pro as in the team summary. Too few games in a role: no stats yet."""
    seats = Counter(n for g in games for n, ok in zip(g["info"]["names"], g["info"]["roster"]) if ok)
    out = []
    for n, count in seats.most_common():
        champ = Counter(g["info"]["champs"][(0 if g["info"]["blue"] else 5) + g["info"]["names"].index(n)] for g in games if n in g["info"]["names"]).most_common(1)[0][0]
        role = ROLE_NAMES[Counter(r for name, r, *_ in past if name == n).most_common(1)[0][0]]
        stats, work, p = [], [], pattern(past, n, pros)
        if p:
            role, pro = p["role"], pros[p["seat"]]
            for label, k, f in COLUMNS:
                if k not in p["mean"] or (p["seat"] == "sup" and k in ("cs15", "cs_late")):
                    continue
                z = (-1 if k in FEWER else 1) * (p["mean"][k] - pro["mean"][k]) / max(pro["sd"][k], 1e-6)
                stats.append({"label": label, "you": f.format(p["mean"][k]), "pro": f.format(pro["mean"][k]), "shade": -1 if z <= -SHORT else 1 if z >= 0 else 0, "far": arrow_count(p["mean"][k], pro, k)})
            work = [{"text": f"{compare(k, p, pros)}.{aim(k, p)}", "tip": tip} for k, tip in p["work"]]
        aims = tuple(g["goal"] for g in tests.get("goals", []) if g["name"] == n and not g.get("stopped"))
        good = strengths(past, p, pros[p["seat"]], ROLES.index(p["seat"]), aims) if p else strengths(past, None, {}, 0)
        out.append({"name": n, "role": role, "games": count, "champ": art.name(champ), "stats": stats, "work": work, **good, "champions": champion_data(n, games, art, tests)})
    return out


def practice_data(p: dict | None) -> dict | None:
    """The practice loop. Its numbers are rounded as its sentence shows them."""
    if not p:
        return None

    def shown(v: float | None) -> float | None:
        return None if v is None else float(p["format"].format(v))

    return {"name": p["name"], "sentence": sentence(p), "start": shown(p["now"]), "target": shown(p["target"]), "level": shown(p["level"]), "played": p["played"], "of": p["practice_games"],
            "verdict": p["verdict"], "tip": p["tip"]}


def streak_data(s: dict | None) -> dict | None:
    """The win streak for the headline, with its date in words."""
    return {"now": s["now"], "best": s["best"], "games": s["games"], "until": day(dt.datetime.fromtimestamp(s["date"] / 1000)), "together": streak.TOGETHER} if s else None


def collect(games: list[dict], bench: dict, pro_map: dict, levers: dict, art: Art, practice: dict | None = None, now: dt.datetime | None = None, tests: dict | None = None) -> dict:
    """Everything the page reads, from all saved games. `tests` is what `optional` found."""
    tests = tests or {}
    now, order = now or dt.datetime.now(), sorted(games, key=lambda g: g["info"]["date"])
    past: list = []
    done, ready, champs, earlier = [], [], set(), Counter()
    for number, g in enumerate(order, 1):
        info = {**g["info"], "when": day(dt.datetime.fromtimestamp(g["info"]["date"] / 1000))}
        d = prepare(g, info, bench, pro_map, art, past)
        done.append(game_data(number, d, bench, pro_map, levers, draft_data(g, d["us"], earlier, tests), tests.get("farm")))
        ready.append(d)
        champs.update(d["champs"])
        past += game_rows(g)  # only now, so a game is never compared with itself or a later one
        earlier.update((n, key_of(c)) for n, ok, c in zip(info["names"], info["roster"], info["champs"][d["us"]:]) if ok)
    wins = [bool(g["info"]["win"]) for g in order]
    people = player_data(games, past, bench["players"], art, tests)
    shown = {key_of(c): art.name(c) for g in order for c in g["info"]["champs"]}
    alike = twins.data(order, people, shown, dict(zip(ROLE_NAMES, ROLES)), key_of, tests.get("pros"))
    aims = goals.by_player(tests.get("goals", []), order)
    people = [{**p, "twin": alike.get(p["name"]), "goals": aims.get(p["name"], [])} for p in people]
    habits = tests.get("pro_habits") or {}
    room = room_data(tests, people, art)
    champs.update(c["name"] for c in (room or {"champs": []})["champs"])  # the draft room shows everyone
    faces = {c: f for c in sorted(champs) if (f := art.face(c))}
    star = max(done[-1]["players"], key=lambda p: p["kda"][0])["champ"] if done else None  # our player with the most kills in the newest game
    return {"made": f"{day(now)}, {now:%H:%M}", "record": {"games": len(wins), "wins": sum(wins), "losses": len(wins) - sum(wins), "last": [sum(wins[-20:]), len(wins[-20:])]},
            "wards": tests.get("wards"), "tilt": tests.get("tilt"), "farm": tests.get("farm_test"), "streak": streak_data(tests.get("streak")), "practice": practice_data(practice), "map": art.map(), "faces": faces, "players": people, "art": {c: art.art("loading", c) for c in sorted(cards(people))}, "splash": {p["champ"]: art.art("splash", p["champ"]) for p in people}, "hero": art.art("splash", star) if star else None, "mastery": tests.get("mastery_day"), "games": done[::-1], "patterns": {**patterns.collect(ready, done, tests.get("setup"), practice), "throws": throws.data(ready, habits.get("throws")), "deaths": deaths.data(ready, habits.get("deaths")), "drafts": drafts.data(done, tests["room"]["checks"], NEW) if tests.get("room") else None}, "room": room, "pro": {"games": bench.get("games"), "even": (levers.get("games") or {}).get("check")}, "draft_note": (tests or {}).get("note", "Matchup numbers are still being tested.")}


def room_data(tests: dict, people: list[dict], art: Art) -> dict | None:
    """What the draft room needs, or nothing if its percentage did not pass. Pools are the champions a player has enough mastery on."""
    room = tests.get("room")
    if not room:
        return None
    champs = [{"id": c, "name": art.name(c), **{k: v[k] for k in ("power", "games", "seats", "picked", "dealt", "tank")}} for c, v in room["champs"].items()]
    pools, ids = tests.get("mastery", {}), {key_of(c["name"]): c["id"] for c in champs}

    def record(p: dict) -> dict[str, list[int]]:
        out: dict[str, list[int]] = {}
        for c in p["champions"]:
            if key_of(c["champ"]) in ids:
                both = out.setdefault(ids[key_of(c["champ"])], [0, 0])
                both[0] += c["wins"]
                both[1] += c["losses"]
        return out

    def roles(p: dict) -> list[int]:
        return [sum(c["games"] for c in p["champions"] if c["role"] == r) for r in ROLE_NAMES]

    return {"champs": sorted(champs, key=lambda c: c["name"]), "side": room["side"], "usual": room["usual"], "mix": room["mix"], "checks": room["checks"], "games": room["games"],
            "until": day(dt.datetime.fromtimestamp(room["until"] / 1000)), "known": NEW, "mastery": room.get("mastery"),
            "roster": [{"name": p["name"], "seat": ROLE_NAMES.index(p["role"]), "pool": {c: n for c, n in pools.get(p["name"], {}).items() if n >= NEW and c in room["champs"]}, "low": {c: n for c, n in pools.get(p["name"], {}).items() if 0 < n < NEW and c in room["champs"]}, "record": record(p), "roles": roles(p)} for p in people]}


def load(path: Path) -> dict:
    """An optional results file. Missing or half-written counts as not there."""
    try:
        got = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    return got if isinstance(got, dict) else {}


def outlines(bushes: list) -> list[str]:
    """Each bush as an SVG path, one strip per row of its squares. The map is 297.4 by 299.6 squares, and SVG counts down from the top."""
    out = []
    for bush in bushes:
        path = ""
        for y in sorted({y for _, y in bush}):
            xs = sorted(x for x, row in bush if row == y)
            for x in (x for x in xs if x - 1 not in xs):
                n = next(n for n in range(1, len(xs) + 1) if x + n not in xs)
                path += f"M{x} {298.6 - y:.1f}h{n}v1h-{n}z"
        out.append(path)
    return out


def optional(root: Path, champions: dict[str, str]) -> dict:
    """Mastery, draft checks and matchups, as far as they exist and passed. `champions` turns Riot's champion numbers into names."""
    out: dict = {}
    saves = sorted((root / "data" / "mastery").glob("*.json"), key=lambda f: int(f.stem))
    if saves and (points := load(saves[-1])):
        names = Counter(who.split("#")[0] for who in points)  # games hold the name without its tag, so two people with one name can't be told apart
        out["mastery"] = {n: {champions[i]: p for i, p in got.items() if i in champions} for who, got in points.items() if names[n := who.split("#")[0]] == 1}
        out["mastery_day"] = day(dt.datetime.fromtimestamp(int(saves[-1].stem)))
    passed = {k for k, v in load(root / "reports" / "results" / "draft_checks.json").get("checks", {}).items() if v.get("pass") is True}
    facts = load(root / "data" / "draft" / "facts.json")
    if passed and facts:
        out |= {"passed": passed, "facts": facts}
    room = load(root / "data" / "draft" / "room.json")
    if room.get("show") is True:  # only once its percentage passed: draft_room.judge_again
        out["room"] = room
    out |= {"wards": wards(root), "farm": load(root / "data" / "farm.json") or None, "farm_test": load(root / "reports" / "results" / "farm.json") or None, "tilt": load(root / "data" / "tilt.json") or None}
    out["goals"] = load(root / "data" / "goals.json").get("goals", [])
    out["streak"] = streak.streak(load(root / "data" / "streak.json"))
    out |= {"pro_habits": load(root / "reports" / "results" / "pro_habits.json"), "pros": load(root / "data" / "pro_styles.json").get("pros")}
    out["setup"] = load(root / "reports" / "results" / "pro_setup.json")
    m = load(root / "data" / "draft" / "matchups.json")
    out |= {"blind": m.get("blind", {}), "show_overall": m.get("pass_strength") is True, "show_cost": m.get("pass_matchups") is True}
    if out["show_cost"]:
        out["pairs"] = m.get("pairs")
    elif m:
        out["note"] = "Matchup numbers were tested and did not predict new games well enough, so they are left out."
    return out


def wards(root: Path) -> dict | None:
    """The pro ward numbers with the bush outlines. Both are needed: data/bushes.json is not shared, because the map is Riot's."""
    found, bushes = load(root / "reports" / "results" / "pro_wards.json"), load(root / "data" / "bushes.json").get("bushes")
    return {**found, "outlines": outlines(bushes)} if found and bushes else None


def fonts() -> str:
    """The page's own fonts, inside the page, so nothing is fetched from anywhere. Both are free (OFL, see flexreview/fonts)."""
    face = "@font-face {{ font-family: '{}'; font-weight: {}; src: url(data:font/woff2;base64,{}) format('woff2'); }}"
    files = sorted(Path(__file__).with_name("fonts").glob("*.woff2"))
    return "\n".join(face.format(*f.stem.split("-"), base64.b64encode(f.read_bytes()).decode()) for f in files)


def page(data: dict, template: str) -> str:
    """The template with the data in it. Every `<` in the data is escaped, so no name can close the script tag or open a comment."""
    if SLOT not in template:
        raise ValueError(f"the template has no {SLOT} for the data to go in")
    text = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    for mark, file in PARTS.items():
        template = template.replace(mark, (Path(__file__).parent / file).read_text(encoding="utf-8"))
    return template.replace(FONTS, fonts()).replace(ASK, Path(__file__).with_name("ask.js").read_text(encoding="utf-8")).replace(SLOT, text.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def main() -> None:
    template = Path(__file__).with_name("team_page.html")
    if not template.exists():
        raise SystemExit(f"The page template is missing: {template}. Nothing was written.")
    games = [read(f) for f in sorted((ROOT / "data" / "stack").glob("*.json.gz"))]
    if not games:
        raise SystemExit("no games yet; run python -m flexreview.pull_stack first")
    bench, pro_map, levers = (json.loads((ROOT / "reports" / "results" / f).read_text(encoding="utf-8")) for f in ("pro_benchmarks.json", "pro_map.json", "pro_levers.json"))
    art = Art()
    champions = {c["key"]: key_of(c["id"]) for c in json.loads((art.dir / "champion.json").read_text(encoding="utf-8"))["data"].values()}
    practice = current(sorted(games, key=lambda g: g["info"]["date"]))
    out = ROOT / "reports" / "private" / "flex_review.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(collect(games, bench, pro_map, levers, art, practice, tests=optional(ROOT, champions)), template.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"wrote {out} ({len(games)} games, {out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
