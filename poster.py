"""Draws a game: `review` (a landscape PDF, one topic a page) and `poster` (one picture of the moment to watch).

Look: matchday poster. Two inks on paper, cobalt for us and red for them; champion art; Haettenschweiler for display.
Champion art and the map come from Riot's Data Dragon and are kept in data/ddragon/ (ignored by git).
"""

from __future__ import annotations

import base64
import html
import json
import urllib.request
from pathlib import Path

from moments import clock, first_to_watch, player_lines, score, verdict

HERE = Path(__file__).resolve().parent
PAPER, INK, US, THEM = "#F1F0EC", "#111111", "#1D3FD1", "#E2341D"
W, H = 560, 720  # the poster; also half a page of the PDF
PW, PH = 1120, 630  # one landscape PDF page, the shape of a PC screen
e = html.escape


class Art:
    """Champion portraits and the map from Riot's Data Dragon, kept in data/ddragon/ (ignored by git)."""

    BASE = "https://ddragon.leagueoflegends.com"

    def __init__(self) -> None:
        self.dir = HERE / "data" / "ddragon"
        self.dir.mkdir(parents=True, exist_ok=True)
        if not (self.dir / "champion.json").exists():
            version = json.loads(self._get(f"{self.BASE}/api/versions.json"))[0]
            (self.dir / "champion.json").write_bytes(self._get(f"{self.BASE}/cdn/{version}/data/en_US/champion.json"))
        d = json.loads((self.dir / "champion.json").read_text(encoding="utf-8"))
        self.version = d["version"]
        self.ids = {self._key(k): c["id"] for c in d["data"].values() for k in (c["id"], c["name"])}
        self.names = {c["id"]: c["name"] for c in d["data"].values()}

    @staticmethod
    def _key(name: str) -> str:
        return "".join(c for c in name.lower() if c.isalnum())

    @staticmethod
    def _get(url: str) -> bytes:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (hobby script)"}), timeout=30) as r:
            return r.read()

    def _image(self, path: str) -> str:
        f = self.dir / path.replace("/", "_")
        if not f.exists():
            f.write_bytes(self._get(f"{self.BASE}/cdn/{self.version}/img/{path}"))
        return "data:image/png;base64," + base64.b64encode(f.read_bytes()).decode()

    def name(self, champ: str) -> str:
        return self.names.get(self.ids.get(self._key(champ), ""), champ)

    def face(self, champ: str) -> str | None:
        i = self.ids.get(self._key(champ))
        return self._image(f"champion/{i}.png") if i else None

    def art(self, kind: str, champ: str) -> str:
        """Riot's splash or loading-screen art. Base skins only: match data does not say which skin was used."""
        i = self.ids.get(self._key(champ))
        if not i:
            return ""
        f = self.dir / f"{kind}_{i}.jpg"
        if not f.exists():
            f.write_bytes(self._get(f"{self.BASE}/cdn/img/champion/{kind}/{i}_0.jpg"))
        return "data:image/jpeg;base64," + base64.b64encode(f.read_bytes()).decode()

    def map(self) -> str:
        return self._image("map/map11.png")


def spread(pts: list[list[float]], gap: float, size: float) -> list[list[float]]:
    """Nudge overlapping portraits apart, so a team fight can still be read."""
    for _ in range(60):
        for i in range(len(pts)):
            for j in range(i):
                dx, dy = pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]
                d = (dx * dx + dy * dy) ** 0.5
                if d < gap:
                    ux, uy = (dx / d, dy / d) if d > 0.01 else (1.0, 0.0)
                    push = (gap - d) / 2
                    pts[i][0] += ux * push
                    pts[i][1] += uy * push
                    pts[j][0] -= ux * push
                    pts[j][1] -= uy * push
        for p in pts:
            p[0], p[1] = (min(size - 11, max(11, v)) for v in p)
    return pts


def signed(x: float) -> str:
    return format(x, "+,.0f").replace("-", "\u2212")


def game_map(g: dict, x: dict, us: int, champs: list[str], art: Art, size: int, tok: int, dark: bool = False) -> str:
    """Where everyone stood just before it went off, with a cross for each death from then to the end of the swing."""
    def at(a: float, b: float) -> tuple[float, float]:
        return a / 14870 * size, size - b / 14980 * size

    f = g["frames"][x["snap"]]
    seen = [i for i in range(10) if f[i][0] is not None]
    dots = "".join(
        f'<i style="left:{a - tok / 2:.1f}px;top:{b - tok / 2:.1f}px;width:{tok}px;height:{tok}px;border:{max(2.2, tok / 11):.1f}px solid '
        f'{US if us <= i < us + 5 else THEM};background-image:url({art.face(champs[i]) or ""})"></i>'
        for i, (a, b) in zip(seen, spread([list(at(*f[i][:2])) for i in seen], tok * 0.86, size)))
    cross, r = "", max(3.6, size / 46)
    for k in g["kills"]:
        if x["start"] <= k[0] <= x["to"] * 60 and k[4]:
            a, b = at(k[4], k[5])
            d = f"M{a - r:.1f} {b - r:.1f}l{2 * r:.1f} {2 * r:.1f}M{a + r:.1f} {b - r:.1f}l{-2 * r:.1f} {2 * r:.1f}"
            for colour, w in ((PAPER, r * 1.25), (THEM if us < k[2] <= us + 5 else US, r * 0.62)):
                cross += f'<path d="{d}" stroke="{colour}" stroke-width="{w:.1f}"/>'
    return (f'<div class="map{" dark" if dark else ""}" style="width:{size}px;height:{size}px"><img src="{art.map()}">{dots}'
            f'<svg width="{size}" height="{size}">{cross}</svg></div>')


BASE = f"""*{{margin:0;padding:0;box-sizing:border-box}} html{{background:{PAPER}}}
body{{background:{PAPER};color:{INK};font:15.5px/1.32 "Franklin Gothic Medium","Arial Narrow",Arial,sans-serif;position:relative;overflow:hidden;-webkit-print-color-adjust:exact}}
.d{{font-family:Haettenschweiler,Impact,sans-serif;font-weight:400;line-height:.86}}
.map{{position:relative;overflow:hidden;background:{PAPER};flex:none}} .map img{{width:100%;height:100%;filter:grayscale(1) invert(1) contrast(1.5) brightness(1.12);mix-blend-mode:multiply;opacity:.55}}
.dark{{background:{INK}}} .dark img{{filter:grayscale(1) contrast(1.25) brightness(.66);mix-blend-mode:normal;opacity:1}} .dark i{{outline:1.5px solid {PAPER}}}
.map i{{position:absolute;border-radius:50%;background-size:116%;background-position:center}} .map svg{{position:absolute;left:0;top:0}}"""


PAGES = f"""@page{{size:{PW}px {PH}px;margin:0}} body{{width:{PW}px;overflow:visible}}
section{{width:{PW}px;height:{PH}px;position:relative;overflow:hidden;break-after:page;background:{PAPER}}} section:last-of-type{{break-after:auto}} .in{{padding:34px 40px}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:26px 44px}} h2{{font:400 46px/.9 Haettenschweiler,Impact,sans-serif;margin-bottom:18px}} h3{{font:400 32px/.9 Haettenschweiler,Impact,sans-serif;margin-bottom:8px}}
.try{{background:{INK};color:{PAPER};padding:0 6px;margin-right:7px}} .note{{font-size:12.5px}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}} th{{font-weight:400;font-size:13.5px;text-align:right;padding:4px 0;vertical-align:bottom}} td{{text-align:right;border-top:2px solid {INK};padding:5px 0}} th:first-child,td:first-child{{text-align:left}}"""
# Shrinks a page's content if a long game makes it taller than the page, so nothing is cut off.
FIT = f"<script>for(const x of document.querySelectorAll('.in')){{const h=x.getBoundingClientRect().height;if(h>{PH})x.style.zoom={PH}/h}}</script>"


def document(title: str, sections: list[str], css: str = "") -> str:
    return f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{e(title)}</title><style>{BASE} {PAGES} {css}</style><body>{"".join(sections)}{FIT}</body></html>'


def headline(win: bool, wc: list[float], minutes: float) -> tuple[str, str]:
    if win and min(wc) < 30:
        return "Won from", f"{min(wc):.0f}%"
    if not win and max(wc) > 70:
        return "Lost from", f"{max(wc):.0f}%"
    return ("Won in" if win else "Lost in"), f"{minutes:.0f} min"


def curve(wc: list[float], swings: list[dict], ph: int = 210) -> str:
    """Win chance as a solid shape. The swings are drawn on it; the three biggest are named."""
    pad, n = 40, len(wc) - 1

    def px(m: float) -> float:
        return W * m / n

    def py(v: float) -> float:
        return pad + ph * (1 - v / 100)

    def line(a: int, b: int) -> str:
        return " ".join(f"{px(k):.1f},{py(wc[k]):.1f}" for k in range(a, b + 1))

    s = [f'<svg width="{W}" height="{pad + ph + 24}" style="display:block"><polygon points="0,{pad + ph} {line(0, n)} {W},{pad + ph}" fill="{US}"/>',
         f'<line x1="0" x2="{W}" y1="{py(50)}" y2="{py(50)}" stroke="{INK}" stroke-dasharray="2 5"/>']
    named = sorted(swings, key=lambda x: -abs(x["move"]))[:3]
    for x in swings:
        good = x["move"] > 0
        s.append(f'<polyline points="{line(x["from"], x["to"])}" fill="none" stroke="{INK if good else THEM}" stroke-width="6" stroke-linejoin="round"/>')
    for x in (x for x in swings if any(x is y for y in named)):
        good, label = x["move"] > 0, x["title"].replace(" the fighting", "").split(",")[0].split(" and ")[0]
        halo = f'paint-order="stroke" stroke="{PAPER}" stroke-width="5" stroke-linejoin="round" font-size="17"'
        if good:
            end = px(x["to"]) > 130
            s.append(f'<text x="{max(px(x["to"]) + 5, 8):.0f}" y="{py(wc[x["to"]]) - 11:.0f}" text-anchor="{"end" if end else "start"}" {halo} fill="{INK}">{e(label)}</text>')
        else:
            mid = (px(x["from"]) + px(x["to"])) / 2
            right = mid < W * 0.68
            y = (py(wc[x["from"]]) + py(wc[x["to"]])) / 2
            s.append(f'<text x="{mid + (14 if right else -14):.0f}" y="{y:.0f}" text-anchor="{"start" if right else "end"}" {halo} fill="{THEM}">{e(label)}</text>')
    s += [f'<text x="{px(k):.0f}" y="{pad + ph + 18}" text-anchor="middle" font-size="14">{k}</text>' for k in range(10, n - 1, 10)]
    return "".join(s) + f'<text x="24" y="{pad + ph + 18}" font-size="14">Minute</text></svg>'


ARROWS = "Arrows compare with the average pro: one is a slight gap, two stacked is a big one (over 2 standard deviations), a dash is about equal. Up means a higher number, so up is bad for deaths."


def arrows(n: int, colour: str) -> str:
    """A chevron up or down for a slight gap, two stacked for an urgent one (n from -2 to 2), a dash for 0."""
    if n == 0:
        path, label = "M2 10H14", "about equal"
    else:
        tops = (7,) if abs(n) == 1 else (3, 10)
        path = "".join(f"M2 {y + 6}L8 {y}L14 {y + 6}" if n > 0 else f"M2 {y}L8 {y + 6}L14 {y}" for y in tops)
        label = f"{'slightly' if abs(n) == 1 else 'far'} {'above' if n > 0 else 'below'}"
    return f'<svg width="16" height="20" viewBox="0 0 16 20" style="vertical-align:-1px" role="img" aria-label="{label}"><path d="{path}" fill="none" stroke="{colour}" stroke-width="3"/></svg>'


def player_block(name: str, champ: str, line: dict, p: dict, art: Art) -> str:
    """Half a page for one player: art and score, what went well, what to work on with something to try, and the numbers."""
    cells = "".join(f'<div><p>{t}</p><p class="d" style="font-size:29px;margin:3px 0 2px;color:{(tone := US if s > 0 else THEM if s < 0 else INK)}">{you} {arrows(far, tone)}</p><p>pro {them}{f", usual {was}" if was else ""}</p></div>'
                    for t, you, them, was, s, far in p["table"])
    good = f'<p style="color:{US}">Went well: {e(". ".join(x[0].upper() + x[1:] if n else x for n, x in enumerate(p["good"])))}.</p>' if p["good"] else ""
    work = "".join(f'<p class="d" style="font-size:27px;margin-top:12px">{e(t)}</p><p style="margin-top:4px">{e(text)}</p><p style="margin-top:4px"><span class="try">Try</span>{e(tip)}</p>' for t, text, tip in p["work"])
    work = work or '<p style="margin-top:9px">At or near pro level on everything we check. Keep doing this.</p>'
    return (f'<div><div style="display:grid;grid-template-columns:128px 1fr;gap:18px;min-height:300px"><div style="background:url({art.art("loading", champ)}) center 12%/cover"></div>'
            f'<div><p class="d" style="font-size:46px">{e(name)}</p><p style="margin:6px 0 9px">{e(champ)}, {line["kills"]} / {line["deaths"]} / {line["assists"]}</p>{good}{work}</div></div><div class="cells">{cells}</div></div>')


def review(d: dict, bench: dict, pro_map: dict, levers: dict, art: Art) -> str:
    """The full review as landscape pages: the game, the moment to watch, the other swings, the players, the team."""
    g, info, m, us = d["g"], d["info"], d["m"], d["us"]
    lines, champs = player_lines(g, us == 0), d["champs"]
    gold = [p["gold15"] or 0 for p in lines]
    top, col = max(1500, *map(abs, gold)), W / 5
    cards = ""
    for i, v in enumerate(gold):
        y = 62 - 56 * v / top
        cards += (f'<div style="position:absolute;left:{i * col}px;width:{col}px;top:{y:.0f}px;height:440px;background:url({art.art("loading", champs[us + i])}) center 0/{440 * 0.62:.0f}px"></div>'
                  f'<div style="position:absolute;left:{i * col}px;width:{col}px;top:{y + 440:.0f}px;height:62px;padding:7px 9px;background:{US if v > 0 else THEM};color:{PAPER}">'
                  f'<p style="font-size:14.5px;white-space:nowrap;overflow:hidden">{e(info["names"][i])}</p><p class="d" style="font-size:31px;margin-top:4px">{signed(v)}</p></div>')
    h1, h2 = headline(info["win"], d["wc"], info["minutes"])
    tally = "".join(f'<div><p>{k}</p><p class="d" style="font-size:42px;margin-top:5px;white-space:nowrap"><span style="color:{US}">{a}</span> <span style="color:{THEM}">{b}</span></p></div>' for k, a, b in score(g, us == 0))
    pages = [f"""<section><div style="position:absolute;left:0;top:0;width:{W}px;height:{PH}px;background:{INK}">{cards}</div><div style="position:absolute;left:{W}px;width:{W}px;top:0;height:{PH}px">
<div style="padding:28px 30px 0"><p class="d" style="font-size:66px;white-space:nowrap">{h1} <span style="font-size:138px;line-height:.74;color:{US if info["win"] else THEM}">{h2}</span></p>
<div style="display:flex;justify-content:space-between;border-top:2px solid {INK};margin-top:18px;padding-top:9px">{tally}</div>
<p style="margin-top:10px">{e(info["when"])}, {info["minutes"]:.0f} minutes{e(info["against"])}. You are blue. The cards sit higher the more gold that player led by at 15 minutes.
Below is your chance of winning, with a dotted line at 50%.</p></div><div style="position:absolute;left:0;bottom:6px">{curve(d["wc"], d["swings"])}</div></div></section>"""]

    lead = first_to_watch(d["swings"])
    if lead:
        kills = f" Kills went {lead['fight']}." if lead["fight"] and "fighting" not in lead["title"] else ""
        pages.append(f"""<section style="background:{INK};color:{PAPER}">{game_map(g, lead, us, champs, art, PH, 50, True)}<div style="position:absolute;left:{PH + 38}px;right:40px;top:34px;font-size:19px">
<p>Watch this first</p><p class="d" style="font-size:150px;margin:12px 0 16px">{clock(lead["start"])}</p><p class="d" style="font-size:50px;color:#FF5A41">{e(lead["title"])}</p>
<p style="margin-top:14px">{e(lead["story"])}{kills}</p><p style="margin-top:12px">{e(lead["pro"])}</p><p style="margin-top:12px">Win chance {lead["before"]:.0f}% to {lead["after"]:.0f}%</p></div>
<p style="position:absolute;left:{PH + 38}px;right:40px;bottom:24px;font-size:14px">The map shows everyone just before it went off. You are the blue rings. Crosses mark deaths, red for yours.</p></section>""")
    rest = "".join(
        f'<div style="display:grid;grid-template-columns:204px 1fr;gap:18px">{game_map(g, x, us, champs, art, 204, 22)}<div><p class="d" style="font-size:42px">{clock(x["start"])}</p>'
        f'<p class="d" style="font-size:28px;margin-top:8px;color:{US if x["move"] > 0 else THEM}">{e(x["title"])}</p><p style="margin-top:7px">{e(x["story"])} {e(x["pro"])}</p><p style="margin-top:5px">Win chance {x["before"]:.0f}% to {x["after"]:.0f}%</p></div></div>'
        for x in d["swings"] if x is not lead)
    if rest:
        pages.append(f'<section><div class="in"><h2>The other big swings</h2><div class="two">{rest}</div></div></section>')

    obs, typical = m["objectives"], bench["typical"]
    habits = []
    if "deaths15" in m:
        habits.append(("deaths15", "Deaths before 15 minutes", f"{m['our_deaths15']}", f"{m['our_deaths15'] - m['deaths15']}", f"{abs(typical['deaths15']['winners']):.0f} fewer than them"))
    habits.append(("alone", "Times caught alone", f"{m['our_alone']}", f"{m['their_alone']}", f"{abs(typical['alone']['winners']):.0f} fewer than them"))
    if "setup" in m:
        a, b = (sum(o[k] for o in obs) / len(obs) for k in ("near_us", "near_them"))
        habits.append(("setup", "Players there before dragon or Baron", f"{a:.1f}", f"{b:.1f}", f"{typical['setup']['winners']:.1f} more than them"))
    shade = {"right": US, "wrong": THEM, "between": INK}
    team = "".join(f'<tr><td>{t}</td><td class="d" style="font-size:31px;color:{shade[verdict(k, m[k], typical)]}">{a}</td><td class="d" style="font-size:31px">{b}</td><td>{w}</td></tr>' for k, t, a, b, w in habits)
    firsts = "".join(
        f'<tr><td>{levers["levers"][k]["label"]}</td><td style="color:{US if m[k] else THEM}">{"You" if m[k] else "Them"}</td><td>{levers["levers"][k]["check"]["win"]:.0f}%</td></tr>'
        for k in ("firstdragon", "firstherald", "firsttower", "firstmidtower", "firstbaron") if m.get(k) is not None)
    q = pro_map["swap"]["minute_quartiles"]
    swap = f"Bot lane moved to mid at minute {m['swap']}." if m["swap"] else "Bot lane never moved to mid."
    whole = f"""<div><h3>Team habits</h3><table><tr><th></th><th>You</th><th>Them</th><th>Typical pro winner</th></tr>{team}</table>
<h3 style="margin-top:20px">Who got there first</h3><table><tr><th></th><th>This game</th><th>Pro teams that get it win</th></tr>{firsts}</table>
<p style="margin-top:9px">{swap} Most pro teams do it between minutes {q[0]:.0f} and {q[4]:.0f}.</p>
<p class="note" style="margin-top:9px">Blue habit numbers match typical pro winners, red ones typical pro losers. Player numbers sit next to the average pro in that role and the player's own usual: blue is pro level or better, black is short of a pro but no worse than usual, red is short of both. {ARROWS} Gold isn't judged, because Gold games have about 2.5 times the kills.
There before dragon or Baron means nearby 15 to 75 seconds before either team took it. The Try lines are common coaching advice matched to the numbers, not something this data proves. Win chance comes from {bench["games"]:,} pro games in the same position, so read it as a guide. One game is a small sample. Not endorsed by Riot Games.</p></div>"""
    halves = [player_block(info["names"][i], champs[us + i], p, d["players"][i], art) for i, p in enumerate(lines)] + [whole]
    pages += [f'<section><div class="in two">{halves[i]}{halves[i + 1]}</div></section>' for i in range(0, 6, 2)]
    return document(info["title"], pages, ".cells{display:grid;grid-template-columns:repeat(3,1fr);gap:12px 14px;margin-top:16px;font-size:13.5px}")


def poster(d: dict, art: Art) -> str | None:
    """The one moment to watch, for the group chat. None if nothing went clearly wrong."""
    x = first_to_watch(d["swings"])
    if not x:
        return None
    others = [o for o in sorted(d["swings"], key=lambda o: o["move"]) if o["move"] < 0 and o is not x][:2]
    after = "Also watch " + " and ".join(f"{clock(o['start'])} ({o['title'][0].lower() + o['title'][1:]})" for o in sorted(others, key=lambda o: o["from"])) if others else ""
    kills = f" Kills went {x['fight']}." if x["fight"] and "fighting" not in x["title"] else ""
    h1, h2 = headline(d["info"]["win"], d["wc"], d["info"]["minutes"])
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Watch this first</title><style>{BASE} body{{width:{W}px;height:{H}px;background:{THEM};color:{PAPER}}}</style><body>
<img src="{art.art("splash", d["champs"][x["star"] if x["star"] is not None else d["us"]])}" style="position:absolute;left:50%;top:44px;height:380px;transform:translateX(-50%)">
<div style="position:absolute;left:0;right:0;top:330px;bottom:0;background:{THEM}"></div>
<div style="position:absolute;left:0;right:0;top:0;height:44px;background:{INK}"></div>
<p style="position:absolute;left:24px;top:10px;font-size:18px">Watch this first</p>
<p style="position:absolute;right:24px;top:10px;font-size:18px">{h1} {h2}, {e(d["info"]["when"])}</p>
<p class="d" style="position:absolute;left:20px;top:196px;font-size:222px;line-height:.8;letter-spacing:-2px">{clock(x["start"])}</p>
<div style="position:absolute;left:24px;top:396px;width:250px;font-size:16px"><p class="d" style="font-size:41px">{e(x["title"])}</p><p style="margin-top:9px">{e(x["story"])}{kills}</p><p style="margin-top:8px">{e(x["pro"])}</p></div>
<div style="position:absolute;right:24px;top:396px">{game_map(d["g"], x, d["us"], d["champs"], art, 240, 28)}</div>
<div style="position:absolute;left:24px;right:24px;bottom:18px;display:flex;justify-content:space-between;align-items:flex-end"><div><p style="font-size:14px;margin-bottom:6px">Win chance</p><p class="d" style="font-size:50px;line-height:.74">{x["before"]:.0f}% <span style="color:{INK}">{x["after"]:.0f}%</span></p></div>
<p style="width:240px;font-size:14px">{e(after)}</p></div></body></html>"""
