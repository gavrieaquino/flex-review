"""Compare the timeline measurements with Oracle's Elixir on the same pro games. Prints agreement; fails if it is poor."""

import polars as pl

from flexreview.research.pro_levers import FIRSTS, load
from flexreview.research.pro_map import load as load_map
from flexreview.timeline import ROLES

g, ms, _ = load_map()
cols = ["gold15", "deaths15", "grubs", *(f"gold15_{r}" for r in ROLES), *(k for k in FIRSTS if k != "firstblood")]
mine = g.select("id", "result").with_columns([pl.Series(c, [None if m.get(c) is None else float(m[c]) for m in ms], dtype=pl.Float64) for c in cols])
j = mine.join(load().rename({"golddiffat15": "gold15"}).select("gameid", "result", *cols), left_on="id", right_on="gameid", suffix="_oe")
print(f"{j.height} games in both sources")
bad = []
for c in ["result", *cols]:
    d = j.drop_nulls([c, f"{c}_oe"])
    tol = 100 if c.startswith("gold") else 0  # the two sources take their gold snapshot at slightly different moments
    same = 100 * ((d[c] - d[f"{c}_oe"]).abs() <= tol).mean()
    print(f"{c:<20} {d.height:>5} games, {same:.1f}% agree")
    if same < 97:
        bad.append(c)
raise SystemExit(f"poor agreement: {bad}" if bad else 0)
