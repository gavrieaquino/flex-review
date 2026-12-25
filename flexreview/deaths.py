"""Where each role dies, next to pros. The rules were fixed in docs/plans/throws_deaths_replay.md before anything was counted."""

from __future__ import annotations

from functools import cache

from flexreview.measure import alone
from flexreview.timeline import ROLES, zone

LANE_ENDS, SIZE, RIVER = 14 * 60, 14850, 2000  # seconds; the map corner to corner; how far x + y can be from the middle and still be river
LEAST, SURE = 3.0, 3.6  # smallest gap worth colouring, in points, and how many standard errors it must be
AREAS = {"top|ours": "top lane, our half", "top|theirs": "top lane, their half", "mid|ours": "mid lane, our half", "mid|theirs": "mid lane, their half",
         "bot|ours": "bot lane, our half", "bot|theirs": "bot lane, their half", "upper|ours": "our jungle, top side", "lower|ours": "our jungle, bot side",
         "upper|theirs": "their jungle, top side", "lower|theirs": "their jungle, bot side", "river|upper": "the river by Baron", "river|lower": "the river by dragon",
         "base|ours": "our base", "base|theirs": "their base"}


def area(x: float, y: float) -> str:
    """One of 14 areas, with our base at the bottom left."""
    z, half, side = zone(x, y), "ours" if x + y < SIZE else "theirs", "upper" if y > x else "lower"
    if z != "jungle":
        return f"{z}|{half}"
    return f"river|{side}" if abs(x + y - SIZE) < RIVER else f"{side}|{half}"


def turned(x: float, y: float, us: int) -> tuple[float, float]:
    """Red side is mirrored along the river: the bases swap and top stays top."""
    return (SIZE - y, SIZE - x) if us else (x, y)


def deaths(g: dict, us: int) -> list[dict]:
    """Per role and phase of one game: deaths by area, and how many were caught alone."""
    out = []
    for i, role in enumerate(ROLES):
        mine = [k for k in g["kills"] if k[2] == us + i + 1 and k[4] is not None]
        for phase in ("lane", "later"):
            part = [k for k in mine if (k[0] <= LANE_ENDS) == (phase == "lane")]
            if part:
                places = [area(*turned(k[4], k[5], us)) for k in part]
                out.append({"key": f"{role}|{phase}", "n": len(part), "alone": sum(alone(g, k, us) for k in part), "areas": {a: places.count(a) for a in set(places)}})
    return out


def spread(rows: list[tuple[int, int]]) -> tuple[float, float]:
    """The share a of n over games, and its standard error worked out game by game, never below that of single deaths."""
    a, n = sum(r[0] for r in rows), sum(r[1] for r in rows)
    p, q = a / n, (a + 1) / (n + 2)
    return p, max(sum((x - p * k) ** 2 for x, k in rows) ** 0.5 / n, (q * (1 - q) / n) ** 0.5)


def summary(found: list[dict]) -> dict:
    out = {}
    for key in dict.fromkeys(f["key"] for f in found):
        rows = [f for f in found if f["key"] == key]
        shares = {a: spread([(f["areas"].get(a, 0), f["n"]) for f in rows]) for a in AREAS}
        out[key] = {"n": sum(f["n"] for f in rows), "alone": round(100 * sum(f["alone"] for f in rows) / sum(f["n"] for f in rows), 1), "areas": {a: [round(100 * p, 2), round(100 * e, 3)] for a, (p, e) in shares.items()}}
    return out


@cache
def shapes() -> dict[str, str]:
    """Each area as an SVG path in squares of 100 units, one strip per row, for a picture 148.7 by 149.8 squares that counts down from the top."""
    out = dict.fromkeys(AREAS, "")
    for y in range(150):
        row = [area(100 * x + 50, 100 * y + 50) for x in range(149)]
        start = 0
        for x in range(1, 150):
            if x == 149 or row[x] != row[start]:
                out[row[start]] += f"M{start} {148.8 - y:.1f}h{x - start}v1h-{x - start}z"
                start = x
    return out


def middle(name: str) -> tuple[float, float]:
    """Where an area's label goes, in the same squares."""
    x, y = {"top|ours": (12, 78), "top|theirs": (72, 135), "mid|ours": (56, 56), "mid|theirs": (92, 92), "bot|ours": (78, 12), "bot|theirs": (135, 72), "upper|ours": (38, 72), "lower|ours": (72, 38),
            "upper|theirs": (76, 110), "lower|theirs": (110, 76), "river|upper": (46, 103), "river|lower": (103, 46), "base|ours": (18, 18), "base|theirs": (131, 131)}[name]
    return x, 149.8 - y


def data(prepared: list[dict], pro: dict | None) -> dict | None:
    """For each role and phase: the areas that stand out, and the share caught alone."""
    if not pro:
        return None
    us, maps = summary([x for d in prepared for x in deaths(d["g"], d["us"])]), {}
    for key, mine in us.items():
        theirs = pro.get(key)
        if not theirs:
            continue
        marks = []
        for a, name in AREAS.items():
            (p, e), (q, f) = mine["areas"][a], theirs["areas"][a]
            if abs(p - q) >= LEAST and abs(p - q) >= SURE * (e * e + f * f) ** 0.5:
                marks.append({"area": a, "name": name, "us": round(p), "pro": round(q), "at": middle(a)})
        maps[key] = {"n": mine["n"], "alone": [round(mine["alone"]), round(theirs["alone"])], "marks": sorted(marks, key=lambda m: m["pro"] - m["us"]),
                     "most": [{"name": AREAS[a], "us": round(v[0]), "pro": round(theirs["areas"][a][0])} for a, v in sorted(mine["areas"].items(), key=lambda x: -x[1][0])[:3]]}
    return {"maps": maps, "shapes": shapes()}
