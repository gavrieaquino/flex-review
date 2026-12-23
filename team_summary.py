"""A shareable PDF on how the stack is doing across all its games: record, one focus, when it wins, and each player.

Each player is compared with the average pro in the role they play most (reports/pro_benchmarks.json, same code). The focus
habit is chosen as before, from how we do against our own opponents.

Run:  .venv/Scripts/python.exe team_summary.py      writes reports/private/team_summary.pdf
"""

from __future__ import annotations

import datetime as dt
import json
from collections import Counter
from pathlib import Path

import numpy as np

from game_report import save_pdf
from measure import measure
from moments import join
from players import CS_GOLD, FEWER, SHORT, arrow_count, history, judged, usual
from poster import ARROWS, INK, PAPER, PW, THEM, US, Art, arrows, document, e
from stack_report import habits
from timeline import ROLES, read

HERE = Path(__file__).resolve().parent
ROLE = dict(zip(range(5), ("top", "jungle", "mid", "bot", "support")))
MIN_GAMES = 8  # in a role before a player is compared
COLUMNS = (("CS at 15", "cs15", "{:.0f}"), ("CS a minute after 15", "cs_late", "{:.1f}"), ("Early deaths", "deaths15", "{:.1f}"), ("In on kills", "share", "{:.0f}%"),
           ("Near dragon, Baron", "setup", "{:.0f}%"), ("Vision a minute", "vision", "{:.1f}"), ("Control wards", "pinks", "{:.1f}"))
TRY = {
    "cs15": "Push the wave in before leaving lane, and look for the camp or wave on the way back.",
    "cs_late": "Pick up a side wave or camp on the way to each fight.",
    "deaths15": "Back off sooner when the enemy jungler isn't showing.",
    "deaths": "Watch your deaths after 15 and look for the one that repeats.",
    "alone": "Before going past your last ward, check that someone can reach you.",
    "share": "Look at the map after each wave or camp, and move when a fight is starting.",
    "setup": "Start walking about a minute before it spawns.",
    "vision": "Buy a control ward each time you go back, and use your trinket when it's ready.",
    "pinks": "Keep a control ward in your bag, and place it a minute before dragon or Baron.",
}
JUNGLE_TRY = {**TRY, "cs15": "Clear the camps on one side before looking for a fight.", "cs_late": "Take a camp on the way to each fight, and on the way out.",
              "deaths15": "Check where their mid and support are before going into their jungle."}
FOCUS_TRY = {
    "Jungle gold at 15 minutes": "Lanes, move first when our jungler is fighting or taking an objective. Jungler, clear on the side you expect to fight.",
    "Support gold at 15 minutes": "Support, go back with your bot laner and move with the jungler for early fights.",
    "Void Grubs": "Decide before minute 7 whether we contest them, and push top and mid first if we do.",
}


def pattern(past: list, name: str, pros: dict) -> dict | None:
    """A player's averages next to the average pro in the role they play most: closest to pro level, and furthest from it."""
    roles = Counter(r for n, r, *_ in past if n == name)
    if not roles or roles.most_common(1)[0][1] < MIN_GAMES:
        return None
    seat, games = roles.most_common(1)[0]
    role, pro = ROLES[seat], pros[ROLES[seat]]
    mean, _, best = usual(past, name, seat)
    gap = {k: (-1 if k in FEWER else 1) * (mean[k] - pro["mean"][k]) / max(pro["sd"][k], 1e-6) for k in judged(role) if k in mean}
    order = sorted(gap, key=gap.__getitem__)
    work = [k for k in order if gap[k] <= -SHORT]
    if "deaths15" in work and "deaths" in work:  # say it once
        work.remove(max(("deaths15", "deaths"), key=work.index))
    tips = JUNGLE_TRY if role == "jng" else TRY
    return {"name": name, "role": ROLE[seat], "seat": role, "games": games, "mean": mean, "best": best, "gap": gap, "good": order[-1] if order and gap[order[-1]] > -SHORT else None,
            "work": [(k, tips[k]) for k in work[:2]]}


def compare(k: str, p: dict, pros: dict) -> str:
    """'CS at 15: 106, pro average 146'."""
    label, f = {"deaths": ("Deaths", "{:.1f}"), "alone": ("Times caught alone", "{:.1f}")}.get(k) or next((t, f) for t, key, f in COLUMNS if key == k)
    return f"{label}: {f.format(p['mean'][k])}, pro average {f.format(pros[p['seat']]['mean'][k])}"


def pro_table(people: list[dict], pros: dict) -> str:
    """Everyone against the average pro in their role. Red is well short, blue is level or better."""
    head = "".join(f"<th>{t}</th>" for t, *_ in COLUMNS)
    rows = ""
    for p in people:
        cells = ""
        for _, k, f in COLUMNS:
            if p["seat"] == "sup" and k in ("cs15", "cs_late") or k not in p["mean"]:
                cells += "<td></td>"
                continue
            pro = pros[p["seat"]]
            z = (-1 if k in FEWER else 1) * (p["mean"][k] - pro["mean"][k]) / max(pro["sd"][k], 1e-6)
            tone = THEM if z <= -SHORT else US if z >= 0 else INK
            cells += f'<td><span class="d" style="font-size:31px;color:{tone}">{f.format(p["mean"][k])} {arrows(arrow_count(p["mean"][k], pro, k), tone)}</span><p style="font-size:13px">pro {f.format(pro["mean"][k])}</p></td>'
        rows += f"<tr><td>{e(p['name'])}, {p['role']}</td>{cells}</tr>"
    shared = {k: float(np.mean([p["gap"][k] for p in people if k in p["gap"]])) for k in ("cs15", "cs_late", "deaths15", "share", "setup", "vision") if any(k in p["gap"] for p in people)}
    names = {"cs15": "early farm", "cs_late": "farm after 15", "deaths15": "early deaths", "share": "joining fights", "setup": "getting to dragon and Baron", "vision": "vision"}
    far = [names[k] for k in sorted(shared, key=shared.__getitem__)[:3] if shared[k] <= -SHORT]
    near = [names[k] for k in shared if shared[k] > -SHORT / 2]
    text = (f"Furthest from pro level as a group: {join(far)}." if far else "") + (f" Close to pro level: {join(near)}." if near else "")
    return f'<table><tr><th></th>{head}</tr>{rows}</table><p style="margin-top:16px;font-size:17px">{text}</p><p class="note" style="margin-top:8px">{ARROWS}</p>'


def bands(ms: list[dict], wins: list[bool]) -> list[tuple[str, int, int]]:
    out = []
    for label, lo, hi in (("3,000+ behind", -1e9, -3000), ("1,000 to 3,000 behind", -3000, -1000), ("Close", -1000, 1000), ("1,000 to 3,000 ahead", 1000, 3000), ("3,000+ ahead", 3000, 1e9)):
        w = [x for m, x in zip(ms, wins) if "gold15" in m and lo <= m["gold15"] < hi]
        out.append((label, sum(w), len(w)))
    return out


def dragons(ms: list[dict]) -> list[tuple[str, int, int]]:
    d = [o for m in ms for o in m["objectives"] if o["kind"] == "DRAGON"]
    cases = (("Only they lost a player", [o for o in d if o["lost_them"] and not o["lost_us"]]), ("Nobody died", [o for o in d if not o["lost_them"] and not o["lost_us"]]),
             ("Only we lost a player", [o for o in d if o["lost_us"] and not o["lost_them"]]))
    return [(label, sum(o["ours"] for o in x), len(x)) for label, x in cases]


def focus_text(name: str, detail: str, past: list) -> str:
    if name != "Jungle gold at 15 minutes":
        return f"{name}: {detail}, averaged over all our games."
    rows = [(n, a["gold15"] - b["gold15"], a["cs15"] - b["cs15"]) for n, r, a, b in past if r == 1 and "gold15" in a]
    gold, cs = -np.mean([x[1] for x in rows]), -np.mean([x[2] for x in rows])
    regular = [n for n, c in Counter(x[0] for x in rows).items() if c >= 5]
    behind = [n for n in regular if np.mean([x[1] for x in rows if x[0] == n]) < 0]
    text = f"Our jungler is {gold:.0f} gold behind at 15 minutes on average"
    text += ", and every regular jungler is behind, so it may be how we play around the jungle rather than one person." if len(behind) == len(regular) > 1 else "."
    if cs * CS_GOLD < gold / 2:
        text += f" Only about {max(0, cs):.0f} CS is missing, so farming more camps would close only part of it."
    return text


def aim(k: str, p: dict) -> str:
    """A first target they already reach in their better games."""
    f = {"cs15": "{:.0f}", "cs_late": "{:.1f}", "vision": "{:.1f}", "share": "{:.0f}%", "setup": "{:.0f}%"}.get(k)
    return f" First target: {f.format(p['best'][k])}." if f and k in p["best"] and p["best"][k] > p["mean"][k] * 1.05 else ""


def build(games: list[dict], past: list, pro: dict, pros: dict, art: Art) -> str:
    ms, wins = [measure(g, g["info"]["blue"]) for g in games], [g["info"]["win"] for g in games]
    seats = Counter(n for g in games for n, ok in zip(g["info"]["names"], g["info"]["roster"]) if ok)
    roster = [n for n, _ in seats.most_common()]
    champs = {n: Counter(g["info"]["champs"][(0 if g["info"]["blue"] else 5) + g["info"]["names"].index(n)] for g in games if n in g["info"]["names"]).most_common(1)[0][0] for n in roster}
    strip = "".join(f'<div style="flex:1;min-width:0"><div style="height:330px;background:url({art.art("loading", champs[n])}) center 6%/{PW / len(roster) * 1.25:.0f}px"></div>'
                    f'<div style="background:{US if i % 2 == 0 else "#1834AE"};color:{PAPER};padding:8px 10px 9px;white-space:nowrap;overflow:hidden"><p>{e(n)}</p><p class="d" style="font-size:32px;margin-top:4px">{seats[n]}</p></div></div>'
                    for i, n in enumerate(roster))
    hs = habits(ms, pro)
    likely = [h for h in hs if h["likely"]]
    focus = likely[0] if likely else hs[0]
    day = [dt.datetime.fromtimestamp(g["info"]["date"] / 1000).date() for g in games]
    last = [w for _, w in sorted(zip([g["info"]["date"] for g in games], wins))][-20:]

    def bars(rows: list[tuple[str, int, int]], what: str) -> str:
        return "".join(f'<div class="bar"><span>{label}</span><div><i style="width:{100 * k / max(1, n):.0f}%;background:{US if k * 2 >= n else THEM}"></i></div><b class="d">{100 * k / max(1, n):.0f}%</b><span>{k} of {n} {what}</span></div>' for label, k, n in rows)

    def lines(rows: list[dict], colour: str) -> str:
        return "".join(f'<p style="margin-top:7px"><span style="color:{colour}">{e(h["name"])}</span>: {e(h["detail"])}</p>' for h in rows) or "<p>Nothing stands out yet.</p>"

    known = [p for n in roster if (p := pattern(past, n, pros))]
    people = []
    for p in known:
        n = p["name"]
        good = f'<p style="margin-top:8px;color:{US}">{"At pro level" if p["gap"][p["good"]] >= 0 else "Closest to pro level"}. {compare(p["good"], p, pros)}.</p>' if p["good"] else ""
        work = "".join(f'<p style="margin-top:9px">Work on. {compare(k, p, pros)}.{aim(k, p)}</p><p style="margin-top:3px"><span class="try">Try</span>{tip}</p>' for k, tip in p["work"])
        people.append(f'<div class="pl"><div style="background:url({art.art("loading", champs[n])}) center 12%/cover;min-height:262px"></div><div><div style="display:flex;justify-content:space-between;align-items:baseline">'
                      f'<p class="d" style="font-size:44px">{e(n)}</p><p>{p["role"]}, {p["games"]} games</p></div>{good}{work or "<p>Near pro level on everything we check.</p>"}</div></div>')
    people.append("""<div class="note"><h3>How to read this</h3><p>Each of us is next to the average pro in the role we play most, from 1,768 pro games of 2026. Nobody in Gold is expected to match a pro. It shows which gaps are biggest.
The first target is a level that player already reaches in their better games. Our games have about 2.5 times the kills of pro games, so some of the gap in deaths comes from that.
The focus and the lists of what we do well and where we slip compare us with our own opponents, because that is what decides our games. The Try lines are common coaching advice matched to the numbers, not something this data proves.
Not endorsed by Riot Games.</p></div>""")
    title = f"Early {focus['name'].removesuffix(' at 15 minutes').lower()}" if focus["name"].endswith(" at 15 minutes") else focus["name"]
    tip = f'<p style="margin-top:20px"><span class="try" style="background:{PAPER};color:{INK}">Try</span>{FOCUS_TRY[focus["name"]]}</p>' if focus["name"] in FOCUS_TRY else ""
    pages = [
        f"""<section><div style="display:flex;background:{INK}">{strip}</div><div style="padding:32px 40px 0;display:flex;gap:44px;align-items:flex-end"><p class="d" style="font-size:170px;line-height:.76;white-space:nowrap"><span style="color:{US}">{sum(wins)}</span><span style="font-size:66px"> wins </span><span style="color:{THEM}">{len(wins) - sum(wins)}</span><span style="font-size:66px"> losses</span></p>
<p style="font-size:17px">{len(games)} flex games with at least four of us, {min(day):%B %Y} to {max(day):%B %Y}. We won {sum(last)} of the last {len(last)}. Under each name is how many games they played, with their most played champion.</p></div></section>""",
        f"""<section style="background:{INK};color:{PAPER}"><div class="in" style="font-size:22px;padding:48px 120px 48px 56px"><p>Our focus for the next 20 games</p><p class="d" style="font-size:92px;margin:18px 0 26px">{e(title)}</p>
<p>{e(focus_text(focus["name"], focus["detail"], past))}</p>{tip}<p style="margin-top:20px">{"This passes our strictest test." if focus["clear"] else "This is our strongest lead, not proven yet. The next 20 games will tell."}</p></div></section>""",
        f"""<section><div class="in two"><div><h3>How often we win, by gold at 15 minutes</h3>{bars(bands(ms, wins), "won")}</div><div><h3>How often we get dragon, by who died just before</h3>{bars(dragons(ms), "taken")}
<p style="margin-top:10px">Just before means in the last minute. Staying alive for that minute goes with taking it.</p></div>
<div style="font-size:17px"><h3>What we do well</h3>{lines([h for h in reversed(hs) if h["likely_good"]], US)}</div><div style="font-size:17px"><h3>Where we slip</h3>{lines(likely, THEM)}</div></div></section>""",
        f'<section><div class="in"><h2>Us next to the average pro</h2>{pro_table(known, pros)}</div></section>',
        *(f'<section><div class="in two">{"".join(people[i:i + 4])}</div></section>' for i in range(0, len(people), 4))]
    return document("Team summary", pages, f""".bar{{display:grid;grid-template-columns:160px 1fr 50px 104px;gap:10px;align-items:center;border-top:2px solid {INK};padding:9px 0}} .bar div{{height:26px;background:#DAD8D1}} .bar i{{display:block;height:26px}} .bar b{{font-size:34px;text-align:right}}
.pl{{display:grid;grid-template-columns:120px 1fr;gap:18px}} .cells{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px 12px;margin-top:11px;font-size:13px}}""")


def main() -> None:
    games = [read(f) for f in sorted((HERE / "data" / "stack").glob("*.json.gz"))]
    if len(games) < 20:
        raise SystemExit(f"{len(games)} games found; run pull_stack.py first (20 or more needed)")
    pro = json.loads((HERE / "reports" / "pro_levers.json").read_text(encoding="utf-8"))
    bench = json.loads((HERE / "reports" / "pro_benchmarks.json").read_text(encoding="utf-8"))
    save_pdf(build(games, history(HERE / "data" / "stack"), pro, bench["players"], Art()), HERE / "reports" / "private" / "team_summary.pdf")


if __name__ == "__main__":
    main()
