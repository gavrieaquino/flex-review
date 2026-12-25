"""How pro teams use the map: when bot and mid trade lanes, and what goes with winning the fight for dragon and Baron.

Uses the timelines fetch_pro.py saved. Positions are once a minute, so timings are good to about a minute.

Run:  .venv/Scripts/python.exe -m flexreview.research.pro_map      writes reports/results/pro_map.json
"""

from __future__ import annotations

import json
from collections import Counter

import numpy as np
import polars as pl

from flexreview.measure import measure
from flexreview.paths import ROOT
from flexreview.research.pro_levers import elo, swing
from flexreview.timeline import ROLES, read, zone


def load() -> tuple[pl.DataFrame, list[dict], dict[str, dict]]:
    rows = [r for r in json.loads((ROOT / "data" / "pro_index.json").read_text(encoding="utf-8"))
            if (ROOT / "data" / "pro" / f"{r['id']}.json.gz").exists() and r["winner"] in ("1", "2")]
    rows = list({r["id"]: r for r in rows}.values())
    g = pl.DataFrame({"id": [r["id"] for r in rows], "teamname": [r["blue"] for r in rows], "red_team": [r["red"] for r in rows],
                      "result": [float(r["winner"] == "1") for r in rows], "date": [r["date"] for r in rows],
                      "league": [r["league"] for r in rows]})
    g = g.with_columns(pl.Series("elo", elo(g)), pl.concat_str(
        [pl.col("date").str.slice(0, 10), pl.min_horizontal("teamname", "red_team"), pl.max_horizontal("teamname", "red_team")],
        separator="|").alias("series"))
    games = {r["id"]: read(ROOT / "data" / "pro" / f"{r['id']}.json.gz") for r in rows}
    return g, [measure(games[i], True) for i in g["id"]], games


def main() -> None:
    g, ms, games = load()
    out: dict = {"games": g.height, "first": g["date"].min(), "last": g["date"].max(),
                 "by_league": dict(Counter(g["league"].to_list()))}

    # Where each role stands, minute by minute (both teams).
    lanes: dict = {r: {} for r in ROLES}
    for m in range(2, 31):
        c = [Counter() for _ in ROLES]
        for x in games.values():
            if len(x["frames"]) > m:
                for i in range(10):
                    c[i % 5][zone(*x["frames"][m][i][:2])] += 1
        for r, k in zip(ROLES, c):
            n = sum(k.values()) - k["base"] - k["none"]
            lanes[r][m] = {z: round(100 * k[z] / n, 1) for z in ("top", "mid", "bot", "jungle")}
    out["where"] = lanes

    # The swap.
    sides = [(m["swap"], m["bot_tower_min"], m["minutes"]) for m in ms] + [(m["their_swap"], m["bot_tower_min"], m["minutes"]) for m in ms]
    when = np.array([s for s, _, _ in sides if s is not None])
    after = np.array([s - b for s, b, _ in sides if s is not None and b is not None])
    out["swap"] = {"teams": len(sides), "swapped": round(100 * len(when) / len(sides), 1),
                   "minute_quartiles": [float(np.percentile(when, q)) for q in (10, 25, 50, 75, 90)],
                   "done_by": {m: round(100 * np.mean([s is not None and s <= m for s, _, n in sides if n >= m]), 1)
                               for m in range(8, 27, 2)},
                   "minutes_after_first_bot_tower": [round(float(np.percentile(after, q)), 1) for q in (25, 50, 75)],
                   "within_2_min_of_bot_tower": round(100 * float(np.mean(np.abs(after) <= 2)), 1)}
    d = g.with_columns(pl.Series("gold15", [m.get("gold15") for m in ms], dtype=pl.Float64))
    for m in (14, 16, 18):
        only = [None if x["minutes"] < m else float((x["swap"] or 99) <= m) - float((x["their_swap"] or 99) <= m) for x in ms]
        e = d.with_columns(pl.Series("only", only, dtype=pl.Float64))
        out["swap"][f"only_we_swapped_by_{m}"] = {"n": int((e["only"].abs() == 1).sum()), "win": swing(e, "only", 1.0),
                                                 "win_same_gold": swing(e, "only", 1.0, ("gold15",))}

    # Dragon and Baron.
    out["objectives"] = {}
    for kind in ("DRAGON", "BARON_NASHOR"):
        obs = [o for m in ms for o in m["objectives"] if o["kind"] == kind]
        obs += [{**o, "ours": not o["ours"], "near_us": o["near_them"], "near_them": o["near_us"], "lost_us": o["lost_them"],
                 "lost_them": o["lost_us"]} for o in obs]  # both teams' view

        def share(rows: list[dict]) -> dict:
            return {"n": len(rows), "took": round(100 * float(np.mean([o["ours"] for o in rows])), 1) if rows else None}

        out["objectives"][kind] = {
            "taken": len(obs) // 2,
            "players_ahead_near_pit": {k: share([o for o in obs if o["near_us"] - o["near_them"] == k]) for k in range(4)},
            "lost_a_player_just_before": share([o for o in obs if o["lost_us"] and not o["lost_them"]]),
            "taker_had_near": round(float(np.mean([o["near_us"] for o in obs if o["ours"]])), 2),
            "loser_had_near": round(float(np.mean([o["near_us"] for o in obs if not o["ours"]])), 2)}
    (ROOT / "reports" / "results" / "pro_map.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "where"}, indent=1))
    for r in ("mid", "bot", "sup"):
        print(r, {m: lanes[r][m] for m in (6, 10, 14, 16, 18, 22)})


if __name__ == "__main__":
    main()
