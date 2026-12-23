"""Draws a game: `review` (a landscape PDF, one topic a page) and `poster` (one picture of the moment to watch).

Look: esports broadcast, after the Worlds 2025 identity (black, tall staggered capitals, a strict grid, small labels). Blue is
us or good, red is them or bad. No Riot logos or event branding. Impact and Bahnschrift come with Windows.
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
BG, FG, US, THEM, MUTE, LINE = "#050506", "#F1F0EC", "#4C7DFF", "#FF4A3D", "#B9B8B3", "#3D3D40"
W, H = 560, 720  # the poster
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


def game_map(g: dict, x: dict, us: int, champs: list[str], art: Art, size: int, tok: int) -> str:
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
            for colour, w in ((FG, r * 1.25), (THEM if us < k[2] <= us + 5 else US, r * 0.62)):
                cross += f'<path d="{d}" stroke="{colour}" stroke-width="{w:.1f}"/>'
    return (f'<div class="map" style="width:{size}px;height:{size}px"><img src="{art.map()}">{dots}'
            f'<svg width="{size}" height="{size}">{cross}</svg></div>')


BASE = f"""*{{margin:0;padding:0;box-sizing:border-box}} html{{background:{BG}}}
body{{background:{BG};color:{FG};font:400 15px/1.4 Bahnschrift,"Segoe UI",Arial,sans-serif;position:relative;overflow:hidden;-webkit-print-color-adjust:exact}}
.h{{font-family:Impact,"Arial Narrow",sans-serif;font-weight:400;text-transform:uppercase;line-height:.92;letter-spacing:-.01em}} .n{{font-family:Impact,"Arial Narrow",sans-serif;font-weight:400;line-height:1}}
.s{{font-size:13px;color:{MUTE}}} .abs{{position:absolute}}
.map{{position:relative;overflow:hidden;background:{BG};flex:none}} .map img{{width:100%;height:100%;filter:grayscale(1) contrast(1.25) brightness(.62)}}
.map i{{position:absolute;border-radius:50%;background-size:116%;background-position:center;outline:1.5px solid {FG}}} .map svg{{position:absolute;left:0;top:0}}"""


PAGES = f"""@page{{size:{PW}px {PH}px;margin:0}} body{{width:{PW}px;overflow:visible}}
section{{width:{PW}px;height:{PH}px;position:relative;overflow:hidden;break-after:page;background:{BG}}} section:last-of-type{{break-after:auto}} .in{{padding:34px 40px}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:26px 44px}} h2{{font:400 48px/.95 Impact,sans-serif;text-transform:uppercase;margin-bottom:20px}} h3{{font:400 27px/1 Impact,sans-serif;text-transform:uppercase;margin-bottom:10px}}
.note{{font-size:12.5px;color:{MUTE}}} table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}} th{{font-weight:400;font-size:13px;color:{MUTE};text-align:right;padding:4px 0;vertical-align:bottom}}
td{{text-align:right;border-top:1px solid {LINE};padding:6px 0}} th+th,td+td{{padding-left:16px}} th:first-child,td:first-child{{text-align:left}}
.row{{display:grid;grid-template-columns:216px 78px 28px 1fr 72px;align-items:center;border-top:1px solid {LINE};height:37px}} .track{{position:relative;height:36px}} .track i{{position:absolute}}"""
# Shrinks a page's content if a long game makes it taller than the page, so nothing is cut off.
FIT = f"<script>for(const x of document.querySelectorAll('.in')){{const h=x.getBoundingClientRect().height;if(h>{PH})x.style.zoom={PH}/h}}</script>"
GRID = "".join(f'<i class="abs" style="left:{40 + k * 1040 / 6:.0f}px;top:0;bottom:0;width:1px;background:#ffffff1c"></i>' for k in range(7))


def document(title: str, sections: list[str], css: str = "") -> str:
    return f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{e(title)}</title><style>{BASE} {PAGES} {css}</style><body>{"".join(sections)}{FIT}</body></html>'


def name_size(name: str, width: float, most: float) -> float:
    """Largest size at which a name in capitals fits on one line (Impact capitals average just over half their size in width)."""
    return min(most, width / 0.57 / max(1, len(name)))


def headline(win: bool, wc: list[float], minutes: float) -> tuple[str, str]:
    if win and min(wc) < 30:
        return "Won from", f"{min(wc):.0f}%"
    if not win and max(wc) > 70:
        return "Lost from", f"{max(wc):.0f}%"
    return ("Won in" if win else "Lost in"), f"{minutes:.0f} min"


def curve(wc: list[float], swings: list[dict], w: int, h: int, labels: bool) -> str:
    """Win chance as a line with 50% dotted. Falls are red and rises blue; `labels` names the three biggest and adds the minutes."""
    top, n = (26, len(wc) - 1) if labels else (4, len(wc) - 1)

    def px(m: float) -> float:
        return w * m / n

    def py(v: float) -> float:
        return top + h * (1 - v / 100)

    def line(a: int, b: int) -> str:
        return " ".join(f"{px(k):.1f},{py(wc[k]):.1f}" for k in range(a, b + 1))

    s = [f'<svg width="{w}" height="{top + h + (24 if labels else 4)}" style="display:block;overflow:visible"><path d="M0 {py(50):.1f}H{w}" stroke="#ffffff66" stroke-dasharray="2 5"/>',
         f'<polyline points="{line(0, n)}" fill="none" stroke="{FG}" stroke-width="2.5" stroke-linejoin="round"/>']
    s += [f'<polyline points="{line(x["from"], x["to"])}" fill="none" stroke="{US if x["move"] > 0 else THEM}" stroke-width="5" stroke-linejoin="round"/>' for x in swings]
    if labels:
        used: list[tuple[float, float]] = []
        for x in sorted(swings, key=lambda x: -abs(x["move"]))[:3]:
            good, label = x["move"] > 0, x["title"].replace(" the fighting", "").split(",")[0].split(" and ")[0]
            a = x["to"]
            left = px(a) < 130
            y = py(wc[a]) - 11 if good else py(wc[a]) + 20
            if any(abs(px(a) - u) < 130 and abs(y - v) < 18 for u, v in used):
                continue  # it would run into a bigger swing's label
            used.append((px(a), y))
            s.append(f'<text x="{px(a) + (6 if left else 0):.0f}" y="{y:.0f}" text-anchor="{"start" if left else "end"}" paint-order="stroke" stroke="{BG}" stroke-width="5" font-size="15" fill="{US if good else THEM}">{e(label)}</text>')
        s += [f'<text x="{px(k):.0f}" y="{top + h + 19}" text-anchor="middle" font-size="13" fill="{MUTE}">{k}</text>' for k in range(10, n - 1, 10)]
        s.append(f'<text x="0" y="{top + h + 19}" font-size="13" fill="{MUTE}">Minute</text>')
    return "".join(s) + "</svg>"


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


def stat_row(t: dict) -> str:
    """One stat on a line: the tall mark is the average pro, the hollow square the player's usual, the solid one this game."""
    tone = US if t["shade"] > 0 else THEM if t["shade"] < 0 else FG
    was = f'<i style="left:calc({t["usual_at"]:.0f}% - 5px);top:13px;width:10px;height:10px;border:1.5px solid {MUTE}"></i>' if t["usual_at"] is not None else ""
    return (f'<div class="row"><span>{t["label"]}</span><b class="n" style="font-size:27px;color:{tone}">{t["you"]}</b>{arrows(t["far"], tone)}'
            f'<div class="track"><i style="left:0;right:0;top:17px;height:2px;background:#ffffff30"></i><i style="left:calc(50% - 1px);top:8px;height:20px;width:2px;background:{FG}"></i>{was}'
            f'<i style="left:calc({t["at"]:.0f}% - 6px);top:12px;width:12px;height:12px;background:{tone}"></i></div><span class="s" style="text-align:right">pro {t["pro"]}</span></div>')


def player_page(name: str, role: str, champ: str, line: dict, p: dict, art: Art) -> str:
    """A page for one player: art and score, what went well, every number on a line, and what to work on with something to try."""
    good = f'<p style="color:{US}">Went well: {e(". ".join(x[0].upper() + x[1:] if n else x for n, x in enumerate(p["good"])))}.</p>' if p["good"] else ""
    work = "".join(f'<div><p class="h" style="font-size:25px">{e(t)}</p><p style="margin-top:6px">{e(text)}</p><p style="margin-top:4px;color:{MUTE}">Try: {e(tip)}</p></div>' for t, text, tip in p["work"])
    work = work or "<p>At or near pro level on everything we check. Keep doing this.</p>"
    return (f'<section><div class="abs" style="left:0;top:0;width:387px;height:{PH}px;background:url({art.art("loading", champ)}) 50% 22%/118%"></div>'
            f'<div class="abs" style="left:0;bottom:0;width:387px;background:{BG};padding:14px 20px 18px 40px"><p class="h" style="white-space:nowrap;font-size:{name_size(name, 325, 84):.0f}px">{e(name)}</p>'
            f'<p style="margin-top:8px">{e(champ)}, {role}, {line["kills"]} / {line["deaths"]} / {line["assists"]}</p></div>'
            f'<div class="abs" style="left:387px;right:0;top:0"><div class="in" style="padding:24px 40px 18px 30px">{good}<div style="margin-top:11px">{"".join(map(stat_row, p["table"]))}</div>'
            f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:30px;margin-top:14px;font-size:13.5px">{work}</div></div></div></section>')


ROLE_NAMES = ("top", "jungle", "mid", "bot", "support")


def review(d: dict, bench: dict, pro_map: dict, levers: dict, art: Art) -> str:
    """The full review as landscape pages: cover, the game, the moment to watch, the other swings, a page a player, the team."""
    g, info, m, us = d["g"], d["info"], d["m"], d["us"]
    lines, champs, lead = player_lines(g, us == 0), d["champs"], first_to_watch(d["swings"])
    star = champs[lead["star"] if lead and lead["star"] is not None else us]
    h1, h2 = headline(info["win"], d["wc"], info["minutes"])
    one, two = h1.split(" ")
    facts = [("Date", e(info["when"])), ("Length", f"{info['minutes']:.0f} minutes"), *((k, f"{a} to {b}") for k, a, b in score(g, us == 0))]
    foot = "".join(f'<div style="padding-left:9px"><p class="s">{k}</p><p style="font-size:18.5px;white-space:nowrap">{v}</p></div>' for k, v in facts)
    pages = [f"""<section><div class="abs" style="right:0;top:0;width:640px;height:{PH}px;background:url({art.art("splash", star)}) 58% 30%/cover"></div><div class="abs" style="left:0;right:0;bottom:0;height:88px;background:{BG}"></div>{GRID}
<p class="abs" style="left:49px;top:14px">{e(info["title"])}</p>
<div class="abs h" style="left:36px;top:48px;font-size:158px;line-height:.9"><p>{one}</p><p style="margin-left:173px">{two}</p><p style="white-space:nowrap;color:{US if info["win"] else THEM}">{h2}</p></div>
<div class="abs" style="left:40px;right:40px;bottom:22px;display:grid;grid-template-columns:repeat(6,1fr)">{foot}</div></section>"""]

    cols = ""
    for i, p in enumerate(lines):
        v = p["gold15"]
        cols += (f'<div><div style="height:206px;background:url({art.art("loading", champs[us + i])}) 50% 16%/112%"></div><p class="h" style="white-space:nowrap;margin-top:12px;font-size:{name_size(info["names"][i], 192, 33):.0f}px">{e(info["names"][i])}</p>'
                 f'<p class="s" style="margin-top:3px">{e(champs[us + i])}, {p["kills"]} / {p["deaths"]} / {p["assists"]}</p>'
                 + (f'<p style="margin-top:3px"><span class="n" style="font-size:27px;color:{US if v > 0 else THEM}">{signed(v)}</span> <span class="s">gold at 15</span></p>' if v is not None else "") + "</div>")
    pages.append(f"""<section><div class="in"><div style="display:grid;grid-template-columns:repeat(5,1fr);gap:16px">{cols}</div>
<div style="display:flex;justify-content:space-between;margin:18px 0 0"><h3 style="margin:0">Our chance of winning</h3><p class="s">Dotted line at 50%. Gold at 15 is against the lane opponent.</p></div>{curve(d["wc"], d["swings"], 1040, 150, True)}</div></section>""")

    if lead:
        kills = f" Kills went {lead['fight']}." if lead["fight"] and "fighting" not in lead["title"] else ""
        pages.append(f"""<section>{game_map(g, lead, us, champs, art, PH, 50)}<div class="abs" style="left:{PH + 38}px;right:40px;top:34px;font-size:18px">
<p>Watch this first</p><p class="h" style="font-size:150px;margin:12px 0 18px">{clock(lead["start"])}</p><p class="h" style="font-size:42px;color:{THEM}">{e(lead["title"])}</p>
<p style="margin-top:16px">{e(lead["story"])}{kills}</p><p style="margin-top:12px">{e(lead["pro"])}</p><p style="margin-top:12px">Win chance {lead["before"]:.0f}% to {lead["after"]:.0f}%</p></div>
<p class="abs s" style="left:{PH + 38}px;right:40px;bottom:24px">The map shows everyone just before it went off. You are the blue rings. Crosses mark deaths, red for yours.</p></section>""")
    rest = "".join(
        f'<div style="display:grid;grid-template-columns:204px 1fr;gap:18px">{game_map(g, x, us, champs, art, 204, 22)}<div><p class="h" style="font-size:42px">{clock(x["start"])}</p>'
        f'<p class="h" style="font-size:24px;margin-top:8px;color:{US if x["move"] > 0 else THEM}">{e(x["title"])}</p><p style="margin-top:8px;font-size:14px">{e(x["story"])} {e(x["pro"])}</p><p style="margin-top:5px;font-size:14px">Win chance {x["before"]:.0f}% to {x["after"]:.0f}%</p></div></div>'
        for x in d["swings"] if x is not lead)
    if rest:
        pages.append(f'<section><div class="in"><h2>The other big swings</h2><div class="two">{rest}</div></div></section>')
    pages += [player_page(info["names"][i], ROLE_NAMES[i], champs[us + i], p, d["players"][i], art) for i, p in enumerate(lines)]

    obs, typical = m["objectives"], bench["typical"]
    habits = []
    if "deaths15" in m:
        habits.append(("deaths15", "Deaths before 15 minutes", f"{m['our_deaths15']}", f"{m['our_deaths15'] - m['deaths15']}", f"{abs(typical['deaths15']['winners']):.0f} fewer than them"))
    habits.append(("alone", "Times caught alone", f"{m['our_alone']}", f"{m['their_alone']}", f"{abs(typical['alone']['winners']):.0f} fewer than them"))
    if "setup" in m:
        a, b = (sum(o[k] for o in obs) / len(obs) for k in ("near_us", "near_them"))
        habits.append(("setup", "Players there before dragon or Baron", f"{a:.1f}", f"{b:.1f}", f"{typical['setup']['winners']:.1f} more than them"))
    shade = {"right": US, "wrong": THEM, "between": FG}
    team = "".join(f'<tr><td>{t}</td><td class="n" style="font-size:27px;color:{shade[verdict(k, m[k], typical)]}">{a}</td><td class="n" style="font-size:27px">{b}</td><td>{w}</td></tr>' for k, t, a, b, w in habits)
    firsts = "".join(
        f'<tr><td>{levers["levers"][k]["label"]}</td><td style="color:{US if m[k] else THEM}">{"You" if m[k] else "Them"}</td><td>{levers["levers"][k]["check"]["win"]:.0f}%</td></tr>'
        for k in ("firstdragon", "firstherald", "firsttower", "firstmidtower", "firstbaron") if m.get(k) is not None)
    q = pro_map["swap"]["minute_quartiles"]
    swap = f"Bot lane moved to mid at minute {m['swap']}." if m["swap"] else "Bot lane never moved to mid."
    pages.append(f"""<section><div class="in"><h2>The team</h2><div class="two"><div><h3>Habits</h3><table><tr><th></th><th>You</th><th>Them</th><th>Typical pro winner</th></tr>{team}</table>
<p style="margin-top:14px">{swap} Most pro teams do it between minutes {q[0]:.0f} and {q[4]:.0f}.</p></div>
<div><h3>Who got there first</h3><table><tr><th></th><th>This game</th><th>Pro teams that get it win</th></tr>{firsts}</table></div></div>
<h3 style="margin-top:26px">How to read this</h3><p class="note">On the player pages, the tall mark is the average pro in that role, the hollow square is the player's usual and the solid square is this game. Blue is pro level or better, white is about equal, or short of a pro but no worse than usual, red is short of both.
{ARROWS} Gold isn't judged, because Gold games have about 2.5 times the kills. Team habits are blue when they match typical pro winners and red when they match typical pro losers. There before dragon or Baron means nearby 15 to 75 seconds before either team took it.
The Try lines are common coaching advice matched to the numbers, not something this data proves. Win chance comes from {bench["games"]:,} pro games in the same position, so read it as a guide. One game is a small sample. Not endorsed by Riot Games.</p></div></section>""")
    return document(info["title"], pages)


def poster(d: dict, art: Art) -> str | None:
    """The one moment to watch, for the group chat. None if nothing went clearly wrong."""
    x = first_to_watch(d["swings"])
    if not x:
        return None
    others = [o for o in sorted(d["swings"], key=lambda o: o["move"]) if o["move"] < 0 and o is not x][:2]
    after = "Also watch " + " and ".join(f"{clock(o['start'])} ({o['title'][0].lower() + o['title'][1:]})" for o in sorted(others, key=lambda o: o["from"])) if others else ""
    kills = f" Kills went {x['fight']}." if x["fight"] and "fighting" not in x["title"] else ""
    h1, h2 = headline(d["info"]["win"], d["wc"], d["info"]["minutes"])
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Watch this first</title><style>{BASE} body{{width:{W}px;height:{H}px}}</style><body>
<div class="abs" style="left:0;right:0;top:44px;height:300px;background:url({art.art("splash", d["champs"][x["star"] if x["star"] is not None else d["us"]])}) 60% 22%/cover"></div>
<p class="abs" style="left:24px;top:11px;font-size:17px">Watch this first</p><p class="abs" style="right:24px;top:11px;font-size:17px">{h1} {h2}, {e(d["info"]["when"])}</p>
<p class="abs h" style="left:20px;top:248px;font-size:172px;line-height:.86">{clock(x["start"])}</p>
<div class="abs" style="left:24px;top:414px;width:262px"><p class="h" style="font-size:32px;color:{THEM}">{e(x["title"])}</p><p style="margin-top:10px">{e(x["story"])}{kills}</p><p style="margin-top:8px">{e(x["pro"])}</p></div>
<div class="abs" style="right:24px;top:414px">{game_map(d["g"], x, d["us"], d["champs"], art, 226, 27)}</div>
<div class="abs" style="left:24px;right:24px;bottom:18px;display:flex;justify-content:space-between;align-items:flex-end"><div><p class="s">Win chance</p><p class="n" style="font-size:38px">{x["before"]:.0f}% <span style="color:{THEM}">{x["after"]:.0f}%</span></p></div>
<p class="s" style="width:226px">{e(after)}</p></div></body></html>"""
