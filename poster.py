"""Draws the two pictures of a game: `review` (everything, one tall page) and `poster` (the one moment to watch).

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
W, H = 560, 720  # review width; poster is 560 x 720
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


def headline(win: bool, wc: list[float], minutes: float) -> tuple[str, str]:
    if win and min(wc) < 30:
        return "Won from", f"{min(wc):.0f}%"
    if not win and max(wc) > 70:
        return "Lost from", f"{max(wc):.0f}%"
    return ("Won in" if win else "Lost in"), f"{minutes:.0f} min"


def curve(wc: list[float], swings: list[dict]) -> str:
    """Win chance as a solid shape. The swings are drawn on it; the three biggest are named."""
    ph, pad, n = 150, 40, len(wc) - 1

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


def review(d: dict, bench: dict, pro_map: dict, levers: dict, art: Art) -> str:
    """The full page."""
    g, info, m, us = d["g"], d["info"], d["m"], d["us"]
    lines, champs = player_lines(g, us == 0), d["champs"]
    gold = [p["gold15"] or 0 for p in lines]
    top, col = max(1500, *map(abs, gold)), W / 5
    cards = ""
    for i, v in enumerate(gold):
        y = 36 - 32 * v / top
        cards += (f'<div style="position:absolute;left:{i * col}px;width:{col}px;top:{y:.0f}px;height:196px;background:url({art.art("loading", champs[us + i])}) center 9%/{col * 1.35:.0f}px"></div>'
                  f'<div style="position:absolute;left:{i * col}px;width:{col}px;top:{y + 196:.0f}px;height:52px;padding:5px 8px;background:{US if v > 0 else THEM};color:{PAPER}">'
                  f'<p style="font-size:14px;white-space:nowrap;overflow:hidden">{e(info["names"][i])}</p><p class="d" style="font-size:26px;margin-top:3px">{signed(v)}</p></div>')
    h1, h2 = headline(info["win"], d["wc"], info["minutes"])
    tally = "".join(f'<div><p>{k}</p><p class="d" style="font-size:46px;margin-top:5px;white-space:nowrap"><span style="color:{US}">{a}</span> <span style="color:{THEM}">{b}</span></p></div>' for k, a, b in score(g, us == 0))

    lead = first_to_watch(d["swings"])
    main = ""
    if lead:
        main = f"""<div style="background:{INK};color:{PAPER};display:flex;gap:18px;padding:22px 24px;margin-top:18px">{game_map(g, lead, us, champs, art, 262, 27, True)}
<div><p>Watch this first</p><p class="d" style="font-size:66px;margin:6px 0 8px">{clock(lead["start"])}</p><p class="d" style="font-size:33px;color:#FF5A41">{e(lead["title"])}</p>
<p style="margin-top:9px">{e(lead["story"])} {f"Kills went {lead['fight']}." if lead["fight"] and "fighting" not in lead["title"] else ""}</p><p style="margin-top:7px">{e(lead["pro"])}</p>
<p style="margin-top:7px">Win chance {lead["before"]:.0f}% to {lead["after"]:.0f}%</p></div></div>"""
    rest = "".join(
        f'<div class="sw"><p class="d" style="font-size:36px">{clock(x["start"])}</p><div><p class="d" style="font-size:25px;color:{US if x["move"] > 0 else THEM}">{e(x["title"])}</p>'
        f'<p style="margin-top:5px">{e(x["story"])} {e(x["pro"])}</p><p style="margin-top:3px">Win chance {x["before"]:.0f}% to {x["after"]:.0f}%</p></div>{game_map(g, x, us, champs, art, 128, 17)}</div>'
        for x in d["swings"] if x is not lead)

    def tint(v: float | None) -> str:
        return f'<td style="color:{US if v > 0 else THEM if v < 0 else INK}">{signed(v)}</td>' if v is not None else "<td></td>"

    players = "".join(
        f'<tr><td><img src="{art.face(champs[us + i]) or ""}" width="30" height="30"><span>{e(info["names"][i])}</span></td><td>{p["kills"]} / {p["deaths"]} / {p["assists"]}</td>'
        f'<td>{p["share"]:.0f}%</td>{tint(p["cs15"])}{tint(p["gold15"])}<td>{p["alone"]}</td></tr>' for i, p in enumerate(lines))
    obs, typical = m["objectives"], bench["typical"]
    habits = []
    if "deaths15" in m:
        habits.append(("deaths15", "Deaths before 15 minutes", f"{m['our_deaths15']}", f"{m['our_deaths15'] - m['deaths15']}", f"{abs(typical['deaths15']['winners']):.0f} fewer than them"))
    habits.append(("alone", "Times caught alone", f"{m['our_alone']}", f"{m['their_alone']}", f"{abs(typical['alone']['winners']):.0f} fewer than them"))
    if "setup" in m:
        a, b = (sum(o[k] for o in obs) / len(obs) for k in ("near_us", "near_them"))
        habits.append(("setup", "Players near dragon and Baron", f"{a:.1f}", f"{b:.1f}", f"{typical['setup']['winners']:.1f} more than them"))
    shade = {"right": US, "wrong": THEM, "between": INK}
    team = "".join(f'<tr><td>{t}</td><td class="d" style="font-size:31px;color:{shade[verdict(k, m[k], typical)]}">{a}</td><td class="d" style="font-size:31px">{b}</td><td>{w}</td></tr>' for k, t, a, b, w in habits)
    firsts = "".join(
        f'<tr><td>{levers["levers"][k]["label"]}</td><td style="color:{US if m[k] else THEM}">{"You" if m[k] else "Them"}</td><td>{levers["levers"][k]["check"]["win"]:.0f}%</td></tr>'
        for k in ("firstdragon", "firstherald", "firsttower", "firstmidtower", "firstbaron") if m.get(k) is not None)
    q = pro_map["swap"]["minute_quartiles"]
    swap = f"Bot lane moved to mid at minute {m['swap']}." if m["swap"] else "Bot lane never moved to mid."
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>{e(info["title"])}</title><style>{BASE}
body{{width:{W}px;padding-bottom:18px}} .p{{padding:0 24px}} h2{{font:400 32px/.9 Haettenschweiler,Impact,sans-serif;margin:26px 0 6px}}
.sw{{display:grid;grid-template-columns:78px 1fr 128px;gap:14px;padding:12px 0;border-top:2px solid {INK}}} .tally{{display:flex;justify-content:space-between;font-size:15px;border-top:2px solid {INK};margin-top:18px;padding-top:9px}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}} th{{font-weight:400;font-size:13.5px;text-align:right;padding:4px 0;vertical-align:bottom}} td{{text-align:right;border-top:2px solid {INK};padding:5px 0}}
th:first-child,td:first-child{{text-align:left}} td img{{vertical-align:middle;margin-right:8px}}</style><body>
<div style="position:relative;height:316px;background:{INK}">{cards}</div>
<div class="p" style="margin-top:20px"><p class="d" style="font-size:66px;white-space:nowrap">{h1} <span style="font-size:138px;line-height:.74;color:{US if info["win"] else THEM}">{h2}</span></p>
<div class="tally">{tally}</div></div>
<p class="p" style="margin-top:12px">{e(info["when"])}, {info["minutes"]:.0f} minutes{e(info["against"])}. You are blue. Cards above sit higher the more gold that player led by at 15 minutes. The shape below is your chance of winning, with a dotted line at 50%.</p>
{curve(d["wc"], d["swings"])}{main}
<div class="p">{f"<h2>The other big swings</h2>{rest}" if rest else ""}
<h2>Players</h2><table><tr><th></th><th>K / D / A</th><th>In on kills</th><th>CS at 15</th><th>Gold at 15</th><th>Caught alone</th></tr>{players}</table>
<h2>Team habits</h2><table><tr><th></th><th>You</th><th>Them</th><th>Typical pro winner</th></tr>{team}</table>
<h2>Who got there first</h2><table><tr><th></th><th>This game</th><th>Pro teams that get it win</th></tr>{firsts}</table>
<p style="margin-top:12px">{swap} Most pro teams do it between minutes {q[0]:.0f} and {q[4]:.0f}.</p>
<p style="margin-top:12px;font-size:12.5px">Your habit numbers are blue when they match typical pro winners and red when they match typical pro losers. CS and gold are against the lane opponent. Win chance comes from {bench["games"]:,} pro games in the same position, so read it as a guide.
Maps show the last one-minute snapshot before it went off, and crosses mark deaths. One game is a small sample. Not endorsed by Riot Games.</p></div></body></html>"""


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
