"""What goes with winning in pro games, using only things a five-stack can also measure in its own games.

Reads Oracle's Elixir files from the lol-autoresearch project (read only; never copied here). Fits on 2024-2025 and
checks the same numbers on 2026. Every estimate controls for team strength (Elo before the game), so it does not just
say "good teams do good things". These are associations in pro games, not proof that copying them causes wins.

Run:  .venv/Scripts/python.exe -m flexreview.research.pro_levers      writes reports/results/pro_levers.json
"""

from __future__ import annotations

import json
import math
from collections import defaultdict

import numpy as np
import polars as pl

from flexreview.paths import ROOT

RAW = ROOT.parent / "lol-autoresearch" / "data" / "raw"
ROLES = ("top", "jng", "mid", "bot", "sup")
MAJOR = ["LCK", "LPL", "LEC", "LCS", "LTA N", "LTA S", "LTA", "LCP", "CBLOL", "PCS", "VCS", "MSI", "WLDs", "EWC", "FST"]
FIRSTS = {"firstblood": "First kill", "firstdragon": "First dragon", "firstherald": "Rift Herald",
          "firsttower": "First tower", "firstmidtower": "First mid tower",
          "firsttothreetowers": "First to three towers", "firstbaron": "First Baron"}
WARM_UP, FIT, CHECK = 2023, (2024, 2025), (2026,)


def load() -> pl.DataFrame:
    """One row per game from blue's side; every difference is blue minus red."""
    text = ["gameid", "date", "league", "side", "position", "teamname"]
    nums = ["result", "gamelength", "golddiffat15", "golddiffat25", "deathsat15", "opp_deathsat15", "void_grubs",
            "opp_void_grubs", "vspm", "controlwardsbought", *FIRSTS]
    d = pl.concat([
        pl.read_csv(RAW / f"{y}_LoL_esports_match_data_from_OraclesElixir.csv", columns=text + nums, infer_schema_length=0)
        .select(*text, *(pl.col(c).cast(pl.Float64, strict=False) for c in nums)) for y in range(WARM_UP, 2027)
    ]).unique(["gameid", "side", "position"], keep="first")
    team = d.filter(pl.col("position") == "team")
    blue, red = team.filter(pl.col("side") == "Blue"), team.filter(pl.col("side") == "Red")
    g = blue.join(red.select("gameid", pl.col("teamname").alias("red_team"), pl.col("vspm").alias("red_vspm"),
                             pl.col("controlwardsbought").alias("red_cw")), on="gameid")
    lanes = (d.filter((pl.col("side") == "Blue") & pl.col("position").is_in(ROLES))
             .pivot("position", index="gameid", values="golddiffat15"))
    g = g.join(lanes.rename({r: f"gold15_{r}" for r in ROLES}), on="gameid", how="left")
    g = g.filter(pl.col("teamname").is_not_null() & pl.col("red_team").is_not_null()).with_columns(
        pl.col("date").str.to_datetime("%Y-%m-%d %H:%M:%S"),
        (pl.col("deathsat15") - pl.col("opp_deathsat15")).alias("deaths15"),
        (pl.col("void_grubs") - pl.col("opp_void_grubs")).alias("grubs"),
        (pl.col("vspm") - pl.col("red_vspm")).alias("vision"),
        ((pl.col("controlwardsbought") - pl.col("red_cw")) / pl.col("gamelength") * 1800).alias("pinks30"),
        pl.col("league").is_in(MAJOR).alias("major")).sort("date", "gameid")
    return g.with_columns(pl.Series("elo", elo(g)), pl.col("date").dt.year().alias("year"),
                          pl.concat_str([pl.col("league"), pl.col("date").dt.date().cast(pl.String),
                                         pl.min_horizontal("teamname", "red_team"),
                                         pl.max_horizontal("teamname", "red_team")], separator="|").alias("series"))


def elo(g: pl.DataFrame, k: float = 32.0) -> list[float]:
    """Blue minus red rating before each game, in log-odds."""
    r: dict[str, float] = defaultdict(lambda: 1500.0)
    out = []
    for b, d, w in g.select("teamname", "red_team", "result").iter_rows():
        x = (r[b] - r[d]) * math.log(10) / 400
        out.append(x)
        step = k * (w - 1 / (1 + math.exp(-x)))
        r[b] += step
        r[d] -= step
    return out


def logit(d: pl.DataFrame, cols: list[str], y: str = "result") -> tuple[np.ndarray, np.ndarray, int]:
    """Logistic fit of blue winning on side, Elo and `cols`. Standard errors are clustered by series."""
    d = d.drop_nulls([*cols, "elo", y])
    x = np.column_stack([np.ones(d.height), d["elo"].to_numpy(), *(d[c].to_numpy() for c in cols)]).astype(float)
    scale = np.maximum(np.abs(x).max(0), 1e-12)
    x, yy, b = x / scale, d[y].to_numpy().astype(float), np.zeros(x.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-x @ b))
        h = np.linalg.inv((x * (p * (1 - p))[:, None]).T @ x)
        step = h @ x.T @ (yy - p)
        b += step
        if np.abs(step).max() < 1e-9:
            break
    ids = d["series"].rank("dense").to_numpy().astype(int) - 1
    s = np.zeros((ids.max() + 1, x.shape[1]))
    np.add.at(s, ids, x * (yy - p)[:, None])
    v = h @ (s.T @ s) @ h
    return (b / scale)[2:], (np.sqrt(np.diag(v)) / scale)[2:], d.height


def pct(z: float) -> float:
    return round(100 / (1 + math.exp(-z)), 1)


def swing(d: pl.DataFrame, col: str, unit: float, also: tuple[str, ...] = ()) -> dict:
    """Win % of the side ahead by `unit`, when the teams (and `also`) are otherwise even."""
    b, se, n = logit(d, [col, *also])
    z, e = b[0] * unit, 1.96 * se[0] * abs(unit)
    return {"win": pct(z), "low": pct(z - e), "high": pct(z + e), "n": n}


def main() -> None:
    g = load().with_columns([(pl.col(c) - 0.5).alias(c) for c in FIRSTS])  # +0.5 blue got it, -0.5 red got it
    both = g.filter(pl.col("year").is_in([*FIT, *CHECK]))
    sets = {"fit": g.filter(pl.col("year").is_in(FIT)), "check": g.filter(pl.col("year").is_in(CHECK)),
            "major": both.filter("major"), "minor": both.filter(~pl.col("major"))}
    out: dict = {"games": {k: v.height for k, v in sets.items()}, "levers": {}, "roles": {}, "leads": {}}
    specs = {"gold15": ("1,000 gold ahead at 15 min", "golddiffat15", 1000.0),
             "deaths15": ("2 fewer deaths by 15 min", "deaths15", -2.0), "grubs": ("All 3 Void Grubs", "grubs", 3.0),
             **{k: (v, k, 0.5) for k, v in FIRSTS.items()}}
    for key, (label, col, unit) in specs.items():
        row: dict = {"label": label, **{s: swing(d, col, unit) for s, d in sets.items()}}
        if key != "gold15":
            row["beyond_gold"] = {s: swing(sets[s], col, unit, ("golddiffat15",)) for s in ("fit", "check")}
        out["levers"][key] = row
    for s, d in sets.items():
        b, se, _ = logit(d, [f"gold15_{r}" for r in ROLES])
        out["roles"][s] = {r: {"win": pct(500 * b[i]), "low": pct(500 * (b[i] - 1.96 * se[i])),
                               "high": pct(500 * (b[i] + 1.96 * se[i]))} for i, r in enumerate(ROLES)}
    out["whole_game"] = {s: {"vision": swing(sets[s], "vision", 1.0, ("golddiffat15",)),
                             "pinks30": swing(sets[s], "pinks30", 5.0, ("golddiffat15",))} for s in ("fit", "check")}
    for at in ("golddiffat15", "golddiffat25"):
        d = both.drop_nulls(at).filter(pl.col(at) != 0).with_columns(
            ((pl.col(at) > 0) == (pl.col("result") == 1)).alias("held"))
        out["leads"][at] = []
        for a, b in ((0, 1000), (1000, 2000), (2000, 3000), (3000, 5000), (5000, 99999)):
            x = d.filter(pl.col(at).abs().is_between(a, b, closed="left"))
            out["leads"][at].append({"from": a, "to": b, "n": x.height, "held": round(100 * x["held"].mean(), 1)})
    (ROOT / "reports" / "results" / "pro_levers.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    for k, r in out["levers"].items():
        print(k, [(s, r[s]["win"], r[s]["low"], r[s]["high"]) for s in sets], {s: v["win"] for s, v in r.get("beyond_gold", {}).items()})
    print(json.dumps({k: out[k] for k in ("games", "roles", "leads", "whole_game")}))


if __name__ == "__main__":
    main()
