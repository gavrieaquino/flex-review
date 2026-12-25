"""Every pro's style in their role and the champions they played in 2026, for flexreview/twins.py. Names only, no links.

Read from Oracle's Elixir where it is, never copied. Each number is compared with everyone in the same role and league.

Run:  .venv/Scripts/python.exe -m flexreview.research.pro_styles      writes data/pro_styles.json
"""

from __future__ import annotations

import json

import polars as pl

from flexreview.paths import ROOT
from flexreview.research.draft import key_of
from flexreview.research.pro_levers import RAW
from flexreview.timeline import ROLES

LEAGUES = ("LCK", "LPL", "LEC", "LCS", "LCP", "CBLOL", "WLDs", "MSI", "EWC", "FST")
COLUMNS = {"cs": "cspm", "cs15": "csat15", "deaths15": "deathsat15", "deaths": "deaths", "vision": "vspm"}


def main() -> None:
    d = pl.read_csv(RAW / "2026_LoL_esports_match_data_from_OraclesElixir.csv", infer_schema_length=0,
                    columns=["league", "date", "position", "playername", "teamname", "champion", "kills", "assists", "teamkills", *COLUMNS.values()])
    d = d.filter(pl.col("league").is_in(LEAGUES) & pl.col("position").is_in(ROLES) & pl.col("playername").is_not_null() & pl.col("champion").is_not_null())
    number = {k: pl.col(c).cast(pl.Float64, strict=False) for k, c in COLUMNS.items()}
    number["share"] = 100 * (pl.col("kills").cast(pl.Float64) + pl.col("assists").cast(pl.Float64)) / pl.col("teamkills").cast(pl.Float64).clip(1)
    d = d.with_columns(**number).with_columns(((pl.col(k) - pl.col(k).mean()) / pl.col(k).std()).over("league", "position").alias(k) for k in number)
    out = []
    for (name, role), rows in d.sort("date").group_by(["playername", "position"], maintain_order=True):
        champs = rows["champion"].value_counts()
        style = {k: round(v, 3) for k in number if (v := rows[k].mean()) is not None}
        out.append({"name": name, "role": role, "team": rows["teamname"][-1], "games": rows.height, "style": style, "champs": {key_of(c): n for c, n in champs.iter_rows()}})
    (ROOT / "data" / "pro_styles.json").write_text(json.dumps({"pros": out}, ensure_ascii=False), encoding="utf-8")
    print(len(out), "players,", sum(p["games"] >= 20 for p in out), "with 20 games")


if __name__ == "__main__":
    main()
