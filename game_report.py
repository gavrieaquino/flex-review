"""One game on one page: what went right, what went wrong, and where to start the replay. Pro games are the yardstick.

    game_report.py                      your newest flex game
    game_report.py SG2_123456           one of your games
    game_report.py --pro ID "Gen.G"     a pro game from that team's side (a demo)

Writes a PDF and a PNG to reports/private/ (your games) or reports/sample/ (pro games).

How it judges, with nothing left to taste:
  moments    a run of minutes in which the win chance kept moving one way; the biggest three each way are shown
  scorecard  right = at least as good as the typical pro team that won; wrong = as bad as the typical one that lost
"""

from __future__ import annotations

import datetime as dt
import html
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from measure import MEASURES, alone, measure, win_chance
from timeline import ROLES, read

HERE = Path(__file__).resolve().parent
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
ROLE = dict(zip(ROLES, ("top", "jungle", "mid", "bot", "support")))
GOOD, BAD, INK, MUTED, RULE = "#1F5FA8", "#B8470B", "#1B1D21", "#646A73", "#D9DCE1"
MIN_MOVE = 4.0  # points of win chance; smaller runs are not worth a replay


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
    """Say what happened in a moment, then the pro fact that bears on it. Only things in the data."""
    us, mine = (0, 100) if blue else (5, 200)
    lo, hi = mo["from"] * 60, mo["to"] * 60
    kills = [k for k in g["kills"] if lo < k[0] <= hi]
    died = [k for k in kills if us < k[2] <= us + 5]
    got = [k for k in kills if not us < k[2] <= us + 5]
    names = {"DRAGON": "dragon", "BARON_NASHOR": "Baron", "RIFTHERALD": "Rift Herald", "HORDE": "Void Grubs"}
    big = [m for m in g["monsters"] if lo < m[0] <= hi and m[2] in names]
    towers = [t for t in g["towers"] if lo < t[0] <= hi]

    def taken(team_is_us: bool) -> list[str]:
        c = Counter(names[m[2]] for m in big if (m[1] == mine) == team_is_us)
        out = [n if k == 1 or n == "Void Grubs" else f"{k} {n}s" for n, k in c.items()]
        n = sum((t[1] == mine) == team_is_us for t in towers)
        return out + ([f"{n} towers" if n > 1 else "a tower"] if n else [])

    ours, theirs = taken(True), taken(False)
    if mo["move"] > 0:
        title = f"You took {join(ours)}" if ours else f"You won the fighting {len(got)} for {len(died)}" if len(got) > len(died) else "You pulled ahead in gold"
    else:
        title = f"You lost {join(theirs)}" if theirs else f"You lost the fighting {len(got)} for {len(died)}" if len(died) > len(got) else "They pulled ahead in gold"
    facts = []
    if kills and ("fighting" not in title):
        facts.append(f"Kills were {len(got)} for you, {len(died)} for them.")
    good = mo["move"] > 0
    if good and theirs or not good and ours:
        facts.append(f"In return, {'they' if good else 'you'} took {join(theirs if good else ours)}.")
    # The set-up for the biggest objective in the moment that went the same way as the moment.
    same = [o for o in objectives if lo < o["min"] * 60 <= hi and o["ours"] == good]
    same.sort(key=lambda o: o["kind"] != "BARON_NASHOR")
    start = snap = None
    if same:
        o = same[0]
        what, stats = ("Baron", pro_map["objectives"]["BARON_NASHOR"]) if o["kind"] == "BARON_NASHOR" else ("dragon", pro_map["objectives"]["DRAGON"])
        gap = o["near_us"] - o["near_them"]
        ahead = stats["players_ahead_near_pit"][str(min(3, abs(gap)))]["took"]
        facts.append(f"Before {what} you had {o['near_us']} near the pit, they had {o['near_them']}."
                     + (f" Pro teams {'3 or more' if abs(gap) >= 3 else abs(gap)} {'up' if gap > 0 else 'down'} there take it {ahead if gap > 0 else 100 - ahead:.0f}% of the time." if gap else ""))
        start = o["min"] * 60 - 60
        snap = int((o["min"] * 60 - 15) // 60)  # the same snapshot the head count above uses
    caught = [k for k in died if alone(g, k, us)]
    if caught and not good:
        facts.append(join([f"{champs[k[2] - 1]} was caught alone at {clock(k[0])}" for k in caught[:2]]) + ".")
    first = min((k[0] for k in (died if not good else got)), default=None)
    start = min(x for x in (start, first - 20 if first else None, float(hi)) if x is not None)
    start = max(lo - 45, start)
    if snap is None:
        snap = min(len(g["frames"]) - 1, max(0, round((start + 20) / 60)))
    return {**mo, "title": title, "facts": facts, "start": start, "snap": snap}


def scorecard(m: dict, typical: dict) -> list[dict]:
    rows = []
    for key, (label, up) in MEASURES.items():
        v = m.get(key)
        if v is None:
            continue
        won, lost = typical[key]["winners"], typical[key]["losers"]
        s = 1 if up else -1
        verdict = "right" if s * v >= s * won else "wrong" if s * v <= s * lost else "between"
        style = "+,.0f" if key.startswith("gold") else ".0f" if key == "our_deaths15" else "+.1f" if up else ".1f"
        you, w, lo = (format(x, style).replace("-", "\u2212") for x in (v, won, lost))
        rows.append({"label": label, "you": you, "won": w, "lost": lo, "verdict": verdict})
    return rows


# ---------------------------------------------------------------------------------------------------------- drawing

def xy(p: tuple[float, float], size: float) -> tuple[float, float]:
    return p[0] / 14900 * size, size - p[1] / 14900 * size


def pt(p: tuple[float, float]) -> str:
    return f"{p[0]:.1f},{p[1]:.1f}"


def small_map(g: dict, mo: dict, blue: bool, size: int = 118) -> str:
    """Our own drawing of the map: three lanes, the river, the pits, and where all ten players stood."""
    us, them = (0, 5) if blue else (5, 0)

    def line(pts: list, width: float, colour: str) -> str:
        return f'<polyline points="{" ".join(pt(xy(p, size)) for p in pts)}" fill="none" stroke="{colour}" stroke-width="{width}" stroke-linejoin="round"/>'

    s = [f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}"><rect width="{size}" height="{size}" rx="4" fill="#EEF0F2"/>',
         line([(2200, 12700), (12700, 2200)], 7, "#DCE6EE"), line([(1300, 1300), (1300, 13500), (13500, 13500)], 5, "#FFFFFF"),
         line([(1300, 1300), (13500, 1300), (13500, 13500)], 5, "#FFFFFF"), line([(1300, 1300), (13500, 13500)], 5, "#FFFFFF")]
    for pit in ((9866, 4414), (5007, 10471)):
        x, y = xy(pit, size)
        s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="none" stroke="#9AA3AD" stroke-width="1"/>')
    f = g["frames"][mo["snap"]]
    for base, colour in ((them, BAD), (us, GOOD)):
        for i in range(5):
            if f[base + i][0] is not None:
                x, y = xy(f[base + i][:2], size)
                s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" fill="{colour}" stroke="#fff" stroke-width="0.8"/>')
    return "".join(s) + "</svg>"


def chart(wc: list[float], marks: list[dict], w: int = 700, h: int = 128) -> str:
    left, top, pw, ph = 34, 8, w - 44, h - 30
    n = len(wc) - 1

    def at(m: float, v: float) -> tuple[float, float]:
        return left + pw * m / n, top + ph * (1 - v / 100)

    s = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-size="10" fill="{MUTED}">']
    for v in (0, 50, 100):
        _, y = at(0, v)
        s.append(f'<line x1="{left}" x2="{left + pw}" y1="{y:.1f}" y2="{y:.1f}" stroke="{RULE}" stroke-width="1"/><text x="{left - 6}" y="{y + 3.5:.1f}" text-anchor="end">{v}%</text>')
    for m in range(0, n + 1, 5):
        x, _ = at(m, 0)
        s.append(f'<text x="{x:.1f}" y="{h - 8}" text-anchor="middle">{m}</text>')
    s.append(f'<polyline points="{" ".join(pt(at(m, v)) for m, v in enumerate(wc))}" fill="none" stroke="{INK}" stroke-width="1.8" stroke-linejoin="round"/>')
    dots = []
    for k in marks:
        colour = GOOD if k["move"] > 0 else BAD
        pts = " ".join(pt(at(m, wc[m])) for m in range(k["from"], k["to"] + 1))
        x, y = at(k["to"], wc[k["to"]])
        y = min(max(y, top + 9), top + ph - 9)
        s.append(f'<polyline points="{pts}" fill="none" stroke="{colour}" stroke-width="3.5" stroke-linejoin="round"/>')
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{colour}"/><text x="{x:.1f}" y="{y + 3.7:.1f}" text-anchor="middle" fill="#fff" font-weight="600">{k["n"]}</text>')
    return "".join(s + dots) + "</svg>"


CSS = f"""
@page{{size:A4;margin:0}} *{{box-sizing:border-box;margin:0;padding:0}}
body{{width:794px;padding:26px 42px 20px;font:13px/1.42 "Segoe UI",Arial,sans-serif;color:{INK};background:#fff}}
h1{{font-size:25px;line-height:1.2;font-weight:600}} h2{{font-size:15.5px;font-weight:600;margin:12px 0 6px}}
.sub{{color:{MUTED};margin-top:3px}} .two{{display:grid;grid-template-columns:1fr 1fr;gap:24px}}
.mo{{display:grid;grid-template-columns:118px 1fr;gap:12px;margin-bottom:11px;break-inside:avoid}}
.mo b{{display:block;font-size:13.5px;line-height:1.3}} .mo p{{font-size:12px;line-height:1.38;color:#3A3E45}}
.n{{display:inline-block;width:17px;height:17px;border-radius:9px;color:#fff;font-size:11px;line-height:17px;text-align:center;margin-right:5px;font-weight:600}}
table{{width:100%;border-collapse:collapse;font-size:12px}} th{{text-align:left;color:{MUTED};font-weight:400;padding:2px 0}}
td{{padding:2px 0;border-top:1px solid {RULE}}} td+td,th+th{{text-align:right;font-variant-numeric:tabular-nums}} .foot{{color:{MUTED};font-size:10.5px;line-height:1.35;margin-top:8px}}
.first{{margin-top:6px;padding:7px 0;border-top:1px solid {RULE};border-bottom:1px solid {RULE};font-size:13.5px}}
"""


def page(g: dict, info: dict, bench: dict, pro_map: dict) -> str:
    blue = info["blue"]
    wc, m, e = win_chance(g, blue, bench["model"]), measure(g, blue), html.escape
    found = [describe(g, x, blue, info["champs"], pro_map, m["objectives"]) for x in moments(g, wc)]
    best = sorted((x for x in found if x["move"] > 0), key=lambda x: -x["move"])[:3]
    worst = sorted((x for x in found if x["move"] < 0), key=lambda x: x["move"])[:3]
    for i, x in enumerate(sorted(best + worst, key=lambda x: x["from"]), 1):
        x["n"] = i
    us = 0 if blue else 5
    peak = max(range(len(wc)), key=wc.__getitem__) if not info["win"] else min(range(len(wc)), key=wc.__getitem__)
    turn = (f"Your best position was a {wc[peak]:.0f}% win chance at {peak} minutes." if not info["win"] else f"Your worst position was a {wc[peak]:.0f}% win chance at {peak} minutes.")
    champs = [", ".join(f"{e(info['names'][i])} ({e(info['champs'][us + i])})" for i in range(5)), ", ".join(e(c) for c in info["champs"][5 - us:10 - us])]

    def cards(xs: list[dict], colour: str) -> str:
        if not xs:
            return f'<p class="sub">No stretch of the game moved the win chance {MIN_MOVE:.0f} points this way.</p>'
        return "".join(
            f'<div class="mo">{small_map(g, x, blue)}<div><b><span class="n" style="background:{colour}">{x["n"]}</span>{e(x["title"])}</b>'
            f'<p>Minutes {x["from"]} to {x["to"]}: win chance {x["before"]:.0f}% to {x["after"]:.0f}%. {e(" ".join(x["facts"]))}</p>'
            f'<p>Replay from <strong>{clock(x["start"])}</strong></p></div></div>' for x in xs)

    colours = {"right": (GOOD, "Right"), "wrong": (BAD, "Wrong"), "between": (MUTED, "In between")}
    card = "".join(f'<tr><td>{e(r["label"])}</td><td>{r["you"]}</td><td>{r["won"]}</td><td>{r["lost"]}</td>'
                   f'<td style="color:{colours[r["verdict"]][0]};font-weight:600">{colours[r["verdict"]][1]}</td></tr>' for r in scorecard(m, bench["typical"]))
    q = pro_map["swap"]["minute_quartiles"]
    swap = (f"You moved bot lane to mid at minute {m['swap']}." if m["swap"] else "You never moved bot lane to mid.") + \
        f" Most pro teams do it between minutes {q[0]:.0f} and {q[4]:.0f}. Doing it earlier doesn't go with winning more, so this isn't scored."
    start = f'<p class="first"><strong>Start your review at {clock(worst[0]["start"])}.</strong> Moment {worst[0]["n"]} cost the most: {-worst[0]["move"]:.0f} points of win chance.</p>' if worst else ""
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>{e(info["title"])}</title><style>{CSS}</style><body>
<h1>{"Won" if info["win"] else "Lost"} in {info["minutes"]:.0f} minutes{e(info["against"])}</h1>
<p class="sub">{e(info["when"])}, {"blue" if blue else "red"} side. {turn}</p>
<p class="sub">{champs[0]}<br>against {champs[1]}</p>
<h2>Your win chance, minute by minute</h2>{chart(wc, best + worst)}{start}
<div class="two"><div><h2 style="color:{BAD}">What went wrong</h2>{cards(worst, BAD)}</div><div><h2 style="color:{GOOD}">What went right</h2>{cards(best, GOOD)}</div></div>
<h2>Compared with pro teams</h2>
<table><tr><th>Measure</th><th>You</th><th>Pro winners</th><th>Pro losers</th><th>Verdict</th></tr>{card}</table>
<p class="sub" style="margin-top:7px;font-size:12px">{swap}</p>
<p class="foot">Maps show where everyone stood at the closest one-minute snapshot: <span style="color:{GOOD}">blue dots are you</span>, <span style="color:{BAD}">orange dots are them</span>.
Win chance is how often pro teams win from the same gold, XP, towers, dragons and Baron ({bench["games"]:,} games, 2026). Right means at least as good as the typical pro winner, wrong as bad as the typical pro loser.
One game is a small sample: use it to pick what to watch, not to judge a player. Not endorsed by Riot Games.</p>
<script>const h=document.body.scrollHeight;if(h>1118)document.body.style.zoom=1118/h</script></body></html>"""


def render(text: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        src = Path(t) / "page.html"
        src.write_text(text, encoding="utf-8")
        base = [str(EDGE), "--headless=new", "--disable-gpu", f"--user-data-dir={t}/profile"]
        for flags in ([f"--print-to-pdf={out.with_suffix('.pdf')}", "--no-pdf-header-footer"],
                      [f"--screenshot={out.with_suffix('.png')}", "--window-size=794,1123", "--force-device-scale-factor=2", "--hide-scrollbars"]):
            subprocess.run([*base, *flags, src.as_uri()], capture_output=True, timeout=60, check=True)
    print(f"wrote {out.with_suffix('.pdf')} and .png")


def pro_game(gid: str, team: str) -> tuple[dict, dict]:
    import polars as pl

    from pro_levers import RAW

    row = next(r for r in json.loads((HERE / "data" / "pro_index.json").read_text(encoding="utf-8")) if r["id"] == gid)
    d = pl.read_csv(RAW / "2026_LoL_esports_match_data_from_OraclesElixir.csv", columns=["gameid", "side", "position", "playername", "champion"],
                    infer_schema_length=0).filter((pl.col("gameid") == gid) & (pl.col("position") != "team"))
    at = {(s, p): (n, c) for s, p, n, c in d.select("side", "position", "playername", "champion").iter_rows()}
    ten = [at[s, p] for s in ("Blue", "Red") for p in ROLES]
    blue = row["blue"] == team
    other = row["red"] if blue else row["blue"]
    return read(HERE / "data" / "pro" / f"{gid}.json.gz"), {
        "blue": blue, "win": (row["winner"] == "1") == blue, "champs": [c for _, c in ten], "names": [n for n, _ in ten[0 if blue else 5:][:5]],
        "minutes": float(row["minutes"]), "against": f" against {other}", "when": f"{team}, {dt.date.fromisoformat(row['date'][:10]):%d %B %Y}", "title": f"{team} against {other}"}


def stack_game(gid: str | None) -> tuple[dict, dict, str]:
    files = sorted((HERE / "data" / "stack").glob("*.json.gz"), key=lambda p: int(p.name.split(".")[0].split("_")[1]))
    if not files:
        raise SystemExit("no games yet; run pull_stack.py first")
    path = HERE / "data" / "stack" / f"{gid}.json.gz" if gid else files[-1]
    g = read(path)
    when = dt.datetime.fromtimestamp(g["info"]["date"] / 1000)
    return g, {**g["info"], "against": "", "when": f"Ranked Flex, {when:%d %B %Y, %H:%M}", "title": "Flex game review"}, path.name.split(".")[0]


def main() -> None:
    bench, pro_map = (json.loads((HERE / "reports" / f).read_text(encoding="utf-8")) for f in ("pro_benchmarks.json", "pro_map.json"))
    if sys.argv[1:2] == ["--pro"]:
        gid = sys.argv[2]
        g, info = pro_game(gid, sys.argv[3])
        out = HERE / "reports" / "sample" / gid
    else:
        g, info, gid = stack_game(sys.argv[1] if len(sys.argv) > 1 else None)
        out = HERE / "reports" / "private" / gid
    render(page(g, info, bench, pro_map), out)


if __name__ == "__main__":
    main()
