"""Where pros ward, by role and side: trinkets, control wards and the support's item wards.

Riot's timelines say when a ward was placed and by whom, but not where. Positions are saved once a minute, so only wards placed within
3 seconds of a saved position are used, at the place where the player stood. A ward can be placed up to 600 units away, so each one counts for the
nearest bush within that distance (data/bushes.json, from bushes.py). That is a good guess, not a certainty. The rest are shown as open ground.
A trinket and the support's item place the same kind of ward, so they share a map ("normal"). Farsight (blue) trinkets are left out of the maps, because they are thrown from far away.

Run:  .venv/Scripts/python.exe -m flexreview.research.pro_wards fetch      ward times from Leaguepedia into data/pro_wards.jsonl (resumes)
      .venv/Scripts/python.exe -m flexreview.research.pro_wards build      writes reports/results/pro_wards.json
"""

from __future__ import annotations

import json
import sys
import time

import numpy as np

from flexreview.paths import ROOT
from flexreview.research.fetch_pro import BATCH, PAUSE_S, call
from flexreview.timeline import ROLES, read, zone

WARDS, RESULT = ROOT / "data" / "pro_wards.jsonl", ROOT / "reports" / "results" / "pro_wards.json"
KINDS = {"YELLOW_TRINKET": "trinket", "CONTROL_WARD": "control", "SIGHT_WARD": "item", "BLUE_TRINKET": "blue"}
CLOSE, LANE_ENDS, SPOTS, REACH, FEWEST = 3, 14 * 60, 8, 700, 100  # seconds, seconds, open spots per map, size of one in map units, wards needed for a map
RANGE, LEAST, OPEN, SQUARE = 600, 1.5, 3.0, 50  # how far a ward can be placed; smallest share worth showing for a bush and for open ground, in percent; size of a bush square
CAMPS = {"blue buff": (3800, 7900), "gromp": (2150, 8450), "wolves": (3800, 6450), "raptors": (6950, 5450), "red buff": (7750, 4000), "krugs": (8400, 2700)}
PLACES = {"dragon": (9866, 4414), "Baron": (5007, 10471), "river, bot side": (11700, 3600), "river, top side": (3100, 11200), "mid river, bot side": (8700, 6200), "mid river, top side": (6100, 8700)}


def placed(tl: dict) -> list[list]:
    """[second, player 1-10, kind] for each ward."""
    return [[round(e["timestamp"] / 1000, 1), e["creatorId"], KINDS[e["wardType"]]] for f in tl.get("info", tl)["frames"] for e in f["events"]
            if e["type"] == "WARD_PLACED" and e.get("wardType") in KINDS and 1 <= e.get("creatorId", 0) <= 10]


def fetch() -> None:
    have = {json.loads(x)["id"] for x in WARDS.read_text(encoding="utf-8").splitlines()} if WARDS.exists() else set()
    rows = {r["id"]: r for r in json.loads((ROOT / "data" / "pro_index.json").read_text(encoding="utf-8")) if (ROOT / "data" / "pro" / f"{r['id']}.json.gz").exists()}
    todo = [r for i, r in rows.items() if i not in have]
    print(f"{len(rows)} games, {len(todo)} to fetch", flush=True)
    with WARDS.open("a", encoding="utf-8") as out:
        for i in range(0, len(todo), BATCH):
            part, more = {r["page"]: r["id"] for r in todo[i:i + BATCH]}, {}
            while True:  # large replies come in pieces
                d = call(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(part), **more)
                for p in d["query"]["pages"]:
                    if "revisions" in p:
                        out.write(json.dumps({"id": part[p["title"]], "wards": placed(json.loads(p["revisions"][0]["slots"]["main"]["content"]))}) + "\n")
                if "continue" not in d:
                    break
                more = d["continue"]
            out.flush()
            if i // BATCH % 25 == 0:
                print(f"{i + len(part)} of {len(todo)}", flush=True)
            time.sleep(PAUSE_S)
    print("done", flush=True)


def stood(frames: list, second: float, player: int) -> tuple[float, float] | None:
    """Where the player was, if a position was saved within 3 seconds of this moment."""
    m = round(second / 60)
    if m >= len(frames) - 1 or abs(second - 60 * m) > CLOSE:  # the last one is saved when the game ends, not on the minute
        return None
    x, y = frames[m][player - 1][:2]
    return None if x is None else (x, y)


def name(x: float, y: float, blue: bool) -> str:
    """The nearest landmark, or the lane or jungle it is in."""
    near = {**PLACES, **{("our " if blue else "their ") + k: v for k, v in CAMPS.items()}, **{("their " if blue else "our ") + k: (14820 - a, 14880 - b) for k, (a, b) in CAMPS.items()}}
    best = min(near, key=lambda k: (near[k][0] - x) ** 2 + (near[k][1] - y) ** 2)
    if (near[best][0] - x) ** 2 + (near[best][1] - y) ** 2 <= 1300**2:
        return best
    z, half = zone(x, y), "our" if (x + y < 14850) == blue else "their"
    if z == "jungle":  # the brush and wall right beside a side lane are part of the lane here
        z = "bot" if y < 3100 or x > 11800 else "top" if x < 3100 or y > 11800 else z
    return f"{half} base" if z == "base" else f"{half} jungle" if z == "jungle" else f"{z} lane, {half} side"


def by_bush(points: np.ndarray, bushes: list[np.ndarray]) -> np.ndarray:
    """The nearest bush within placing range of each point, or -1."""
    away = np.stack([((points[:, None] - b[None]) ** 2).sum(2).min(1) for b in bushes], 1)
    return np.where(away.min(1) <= RANGE**2, away.argmin(1), -1)


def spots(points: np.ndarray, blue: bool, of: int | None = None) -> list[dict]:
    """The busiest places, one after another: the point with the most wards around it, then the same again without those. Shares are of `of` wards."""
    left, out = points, []
    for _ in range(SPOTS):
        if len(left) < 5:
            break
        close = ((left[:, None] - left[None]) ** 2).sum(2) <= REACH**2
        group = close[close.sum(1).argmax()]
        x, y = left[group].mean(0)
        out.append({"x": round(100 * x / 14870, 1), "y": round(100 - 100 * y / 14980, 1), "share": round(100 * int(group.sum()) / (of or len(points)), 1), "name": name(x, y, blue)})
        left = left[~group]
    return out


def one_map(points: np.ndarray, blue: bool, bushes: list[np.ndarray]) -> dict:
    """Share of the wards by each bush and on open ground, and the places that got the most."""
    at, n = by_bush(points, bushes), len(points)
    shares = {i: round(100 * int(c) / n, 1) for i, c in enumerate(np.bincount(at[at >= 0], minlength=len(bushes))) if 100 * c / n >= LEAST}
    open_ = [s for s in spots(points[at < 0], blue, n) if s["share"] >= OPEN]
    places: dict[str, float] = {}
    for where, share in [(name(*bushes[i].mean(0), blue), s) for i, s in shares.items()] + [(s["name"], s["share"]) for s in open_]:
        places[where] = places.get(where, 0) + share
    top = sorted(places.items(), key=lambda x: -x[1])[:3]
    return {"n": n, "bushes": shares, "open": open_, "top": [[k, round(v)] for k, v in top], "by_bush": round(100 * float((at >= 0).mean()))}


def build() -> None:
    bushes = [SQUARE * (np.array(b, float) + 0.5) for b in json.loads((ROOT / "data" / "bushes.json").read_text(encoding="utf-8"))["bushes"]]
    games = [json.loads(x) for x in WARDS.read_text(encoding="utf-8").splitlines()]
    games = list({g["id"]: g for g in games}.values())
    found: dict[tuple, list] = {}
    totals: dict[tuple, int] = {}
    for g in games:
        frames = read(ROOT / "data" / "pro" / f"{g['id']}.json.gz")["frames"]
        for t, p, kind in g["wards"]:
            side, role = "blue" if p <= 5 else "red", ROLES[(p - 1) % 5]
            totals[role, kind] = totals.get((role, kind), 0) + 1
            if kind != "blue" and (at := stood(frames, t, p)) and zone(*at) != "base":
                found.setdefault((side, role, "control" if kind == "control" else "normal", "lane" if t < LANE_ENDS else "later"), []).append(at)
    maps = {"|".join(k): one_map(np.array(v, float), k[0] == "blue", bushes) for k, v in sorted(found.items()) if len(v) >= FEWEST}
    out = {"games": len(games), "each": {f"{r}|{k}": round(n / 2 / len(games), 1) for (r, k), n in sorted(totals.items())}, "maps": maps}
    RESULT.write_text(json.dumps(out) + "\n", encoding="utf-8")
    print(len(games), out["each"])
    for k, v in maps.items():
        print(k, v["n"], f"{v['by_bush']}% by a bush", v["top"])


if __name__ == "__main__":
    {"fetch": fetch, "build": build}[sys.argv[1]]()
