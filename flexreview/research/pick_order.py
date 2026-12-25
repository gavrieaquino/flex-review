"""Picking second in lane: does the laner whose champion was picked later than the opponent's have more gold at 15, and win more?

Plan: docs/plans/draft.md, "Matchups, blind picks and picking second", item 3. Reads Oracle's Elixir as pro_levers.py does (read only; never copied here).
Teams choose who gets to pick late, so this is an association, not a cause.

Settled before any outcome was looked at:
- Blue picked first in every 2024 and 2025 game, so in those seasons "side" and "which team picked first" are one control. They are separate only in 2026.
- A few leagues list many drafts from top to support instead of in the order picked. A game is dropped if both teams' picks run exactly top to support, and so
  is every game of a league's season where more than 5% of games do. By chance it should be well under 1%.
- Gold is fitted with a separate side advantage for each lane, so a lane that is often picked late on one side does not count as an effect of picking late.

Run:  .venv/Scripts/python.exe -m flexreview.research.pick_order          writes reports/results/pick_order.json
      .venv/Scripts/python.exe -m flexreview.research.pick_order order    only the checks on the draft order, no outcomes
"""

from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

from flexreview.paths import ROOT
from flexreview.research.draft import WIDE
from flexreview.research.pro_levers import CHECK, FIT, RAW, ROLES, load, logit, pct

LANES = ("top", "mid", "bot")
PICKS, BANS = [f"pick{i}" for i in range(1, 6)], [f"ban{i}" for i in range(1, 6)]
SLOTS = {1: (1, 4, 5, 8, 9), 0: (2, 3, 6, 7, 10)}  # by firstPick: where a team's five picks fall among the ten
LISTED, COMMON = 0.05, 50  # share of games in role order that rules out a league's season; games for a champion to get its own strength


def slot(first: int, pick: int) -> int:
    """Place among the ten picks of a team's pick 1 to 5."""
    return SLOTS[first][pick - 1]


def read_drafts() -> pl.DataFrame:
    """One row per team per game: who picked first, the picks and bans in the file's order, and each role's champion."""
    cols = ["gameid", "league", "patch", "side", "position", "champion", "firstPick", *PICKS, *BANS]
    d = pl.concat([pl.read_csv(RAW / f"{y}_LoL_esports_match_data_from_OraclesElixir.csv", columns=cols, infer_schema_length=0).select(*cols, pl.lit(y).alias("season")) for y in (*FIT, *CHECK)])
    d = d.unique(["gameid", "side", "position"], keep="first")
    who = d.filter(pl.col("position").is_in(ROLES)).pivot("position", index=["gameid", "side"], values="champion")
    team = d.filter(pl.col("position") == "team").drop("position", "champion").with_columns(pl.col("firstPick").cast(pl.Float64, strict=False).cast(pl.Int64))
    return team.join(who, on=["gameid", "side"])


def usable(t: pl.DataFrame) -> pl.DataFrame:
    """Teams from games with all ten picks and exactly one first-picking team, marked `listed` if both teams' picks run top to support."""
    t = t.drop_nulls([*PICKS, "firstPick", *ROLES]).with_columns(pl.all_horizontal(pl.col(p) == pl.col(r) for p, r in zip(PICKS, ROLES)).alias("in_role_order"))
    t = t.filter((pl.len().over("gameid") == 2) & (pl.col("firstPick").sum().over("gameid") == 1))
    return t.with_columns(pl.col("in_role_order").all().over("gameid").alias("listed")).with_columns(pl.col("listed").mean().over("league", "season").alias("listed_share"))


def kept(t: pl.DataFrame) -> pl.DataFrame:
    return t.filter(~pl.col("listed") & (pl.col("listed_share") <= LISTED))


def lane_order(t: pl.DataFrame) -> pl.DataFrame:
    """One row per game: +1 for each lane where blue's champion was picked later than red's, -1 where earlier, and the net count."""
    when = [pl.coalesce(pl.when(pl.col(p) == pl.col(r)).then(pl.when(pl.col("firstPick") == 1).then(slot(1, i)).otherwise(slot(0, i))) for i, p in enumerate(PICKS, 1)).alias(f"when_{r}") for r in LANES]
    t = t.with_columns(when).select("gameid", "side", "firstPick", *(f"when_{r}" for r in LANES), *LANES)
    g = t.filter(pl.col("side") == "Blue").join(t.filter(pl.col("side") == "Red"), on="gameid", suffix="_red").drop_nulls()
    g = g.with_columns((pl.col(f"when_{r}") - pl.col(f"when_{r}_red")).sign().cast(pl.Float64).alias(f"second_{r}") for r in LANES)
    return g.select("gameid", (2.0 * pl.col("firstPick") - 1).alias("first"), *(f"second_{r}" for r in LANES), pl.sum_horizontal(f"second_{r}" for r in LANES).alias("net"), *LANES, *(f"{r}_red" for r in LANES))


def order_checks(raw: pl.DataFrame) -> dict:
    """Is the file's order the draft order? Uses no outcomes.

    Two signs. Exact role order should be rare. And teams take the most wanted champions first, so how contested a champion is (its share of games picked or
    banned on that patch, above its role's average) should fall from pick 1 to pick 5, and the first-picking team's pick 1 should be the most contested of all.
    """
    out: dict = {}
    for (season,), t in raw.sort("season").group_by("season", maintain_order=True):
        u = usable(t)
        seen = pl.concat([t.select("patch", pl.col(c).alias("champion")) for c in (*PICKS, *BANS)]).drop_nulls().group_by("patch", "champion").len()
        seen = seen.join(t.group_by("patch").agg(pl.col("gameid").n_unique().alias("games")), on="patch").select("patch", "champion", (100 * pl.col("len") / pl.col("games")).alias("contested"))
        role = u.unpivot(ROLES, index=["gameid", "side"], variable_name="role", value_name="champion")
        long = u.unpivot(PICKS, index=["gameid", "side", "patch", "firstPick", "listed", "listed_share", "in_role_order"], variable_name="pick", value_name="champion")
        long = long.join(role, on=["gameid", "side", "champion"]).join(seen, on=["patch", "champion"]).with_columns(pl.col("contested") - pl.col("contested").mean().over("role"))

        def by_pick(d: pl.DataFrame) -> list[float]:
            return [round(v, 1) for v in d.group_by("pick").agg(pl.col("contested").mean()).sort("pick")["contested"].to_list()]

        good = kept(long)
        out[str(season)] = {
            "games": t["gameid"].n_unique(), "with the full order": u.height // 2, "blue picked first": u.filter((pl.col("side") == "Blue") & (pl.col("firstPick") == 1)).height,
            "both teams in role order": u.filter("listed").height // 2, "teams in role order %": round(100 * u["in_role_order"].mean(), 1), "kept": kept(u).height // 2,
            "leagues dropped": sorted(u.filter(pl.col("listed_share") > LISTED)["league"].unique().to_list()),
            "role share by pick %": {p: {r: round(100 * (u[p] == u[r]).mean(), 1) for r in ROLES} for p in PICKS},
            "contested, pick 1 to 5": {"blue first": {s: by_pick(good.filter((pl.col("side") == s) & ((pl.col("firstPick") == 1) == (s == "Blue")))) for s in ("Blue", "Red")},
                                       "red first": {s: by_pick(good.filter((pl.col("side") == s) & ((pl.col("firstPick") == 1) == (s == "Red")))) for s in ("Blue", "Red")},
                                       "one team in role order": by_pick(good.filter("in_role_order")), "dropped": by_pick(long.filter(pl.col("listed") | (pl.col("listed_share") > LISTED)))}}
    return out


def line(x: np.ndarray, y: np.ndarray, ids: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Least squares with standard errors clustered by `ids`."""
    h = np.linalg.inv(x.T @ x)
    b = h @ x.T @ y
    at = np.unique(ids, return_inverse=True)[1]
    s = np.zeros((at.max() + 1, x.shape[1]))
    np.add.at(s, at, x * (y - x @ b)[:, None])
    return b, np.sqrt(np.diag(h @ (s.T @ s) @ h))


def champion_columns(g: pl.DataFrame, lanes: tuple[str, ...]) -> dict[str, pl.Series]:
    """+1 if blue has the champion in that lane, -1 if red does. The lane's most played champion and those under 50 games are the baseline."""
    out = {}
    for r in lanes:
        n = pl.concat([g[r], g[f"{r}_red"].alias(r)]).value_counts(sort=True)
        for c in n.filter(pl.col("count") >= COMMON)[r].to_list()[1:]:
            out[f"{r}|{c}"] = (g[r] == c).cast(pl.Float64) - (g[f"{r}_red"] == c).cast(pl.Float64)
    return out


def firsts(g: pl.DataFrame) -> list[str]:
    """Which team picked first, where it varies. Where it does not, it is the same thing as side."""
    return ["first"] if g["first"].n_unique() > 1 else []


def gold(g: pl.DataFrame, lanes: tuple[str, ...] = LANES, champions: bool = False) -> dict:
    """Gold at 15 of the laner picked later over the one picked earlier, beyond side, team strength and who picked first."""
    parts, y, ids = [], [], []
    extra = champion_columns(g, lanes) if champions else {}
    g = g.with_columns(s.alias(k) for k, s in extra.items())
    for i, r in enumerate(lanes):
        d = g.drop_nulls([f"gold15_{r}", "elo"])
        side = np.zeros((d.height, len(lanes)))
        side[:, i] = 1
        own = np.zeros((d.height, len(extra)))
        for j, k in enumerate(extra):
            if k.startswith(f"{r}|"):
                own[:, j] = d[k].to_numpy()
        parts.append(np.column_stack([d[f"second_{r}"].to_numpy(), side, d["elo"].to_numpy(), *(d[c].to_numpy() for c in firsts(g)), own]))
        y.append(d[f"gold15_{r}"].to_numpy())
        ids.append(d["gameid"].to_numpy())
    b, se = line(np.vstack(parts), np.concatenate(y), np.concatenate(ids))
    return {"effect": round(float(b[0]), 1), "low": round(float(b[0] - WIDE * se[0]), 1), "high": round(float(b[0] + WIDE * se[0]), 1), "games": len(set(np.concatenate(ids))), "lanes": sum(map(len, y))}


def win(g: pl.DataFrame, col: str = "net", champions: bool = False) -> dict:
    """Win chance, in points above an even game, for each lane more that a team picked later. `effect` is in log-odds. Ranges are clustered by series, as in pro_levers.py."""
    extra = champion_columns(g, LANES) if champions else {}
    b, se, n = logit(g.with_columns(s.alias(k) for k, s in extra.items()), [col, *firsts(g), *extra])
    low, high = b[0] - WIDE * se[0], b[0] + WIDE * se[0]
    return {"effect": round(float(b[0]), 4), "low": round(float(low), 4), "high": round(float(high), 4), "points": [round(pct(v) - 50, 1) for v in (b[0], low, high)], "games": n}


def passes(fit: dict, check: dict) -> bool:
    """The older seasons' range leaves out zero, and the check season has the same sign at half the size or more."""
    return bool((fit["low"] > 0 or fit["high"] < 0) and check["effect"] * np.sign(fit["effect"]) >= abs(fit["effect"]) / 2)


def study(g: pl.DataFrame) -> dict:
    """Both outcomes in the older seasons and the check season, then the extras, which can't pass or fail."""
    sets = {"fit": g.filter(pl.col("year").is_in(FIT)), "check": g.filter(pl.col("year").is_in(CHECK))}
    out: dict = {"gold at 15": {s: gold(d) for s, d in sets.items()}, "winning": {s: win(d) for s, d in sets.items()}}
    for r in out.values():
        r["pass"] = passes(r["fit"], r["check"])
    out["descriptive only"] = {
        "each lane, gold at 15": {r: {s: gold(d, (r,)) for s, d in sets.items()} for r in LANES}, "each lane, winning": {r: {s: win(d, f"second_{r}") for s, d in sets.items()} for r in LANES},
        "champion strength controlled, gold at 15": {s: gold(d, champions=True) for s, d in sets.items()}, "champion strength controlled, winning": {s: win(d, champions=True) for s, d in sets.items()}}
    return out


def say(r: dict) -> str:
    """The result in plain English."""
    def g(v: dict) -> str:
        return f"{v['effect']:+.0f} gold ({v['low']:+.0f} to {v['high']:+.0f})"

    def w(v: dict) -> str:
        return "{:+.1f} points ({:+.1f} to {:+.1f})".format(*v["points"])

    a, b, x = r["gold at 15"], r["winning"], r["descriptive only"]
    lines = ["Picking second in lane, pro games. Associations, not causes: teams choose who picks late.",
             f"Gold at 15 for the later-picked laner: {g(a['fit'])} in {FIT[0]}-{FIT[-1]}, {g(a['check'])} in {CHECK[0]}. {'Passes' if a['pass'] else 'Does not pass'}.",
             f"Win chance for each lane more picked later: {w(b['fit'])} in {FIT[0]}-{FIT[-1]}, {w(b['check'])} in {CHECK[0]}. {'Passes' if b['pass'] else 'Does not pass'}.", "Descriptive only, never a pass:"]
    for lane in LANES:
        lines.append(f"  {lane}: {g(x['each lane, gold at 15'][lane]['fit'])}, then {g(x['each lane, gold at 15'][lane]['check'])}; winning {w(x['each lane, winning'][lane]['fit'])}, then {w(x['each lane, winning'][lane]['check'])}")
    c, d = x["champion strength controlled, gold at 15"], x["champion strength controlled, winning"]
    return "\n".join([*lines, f"  with champion strength controlled: {g(c['fit'])}, then {g(c['check'])}; winning {w(d['fit'])}, then {w(d['check'])}"])


def main() -> None:
    raw = read_drafts()
    order = order_checks(raw)
    if sys.argv[1:] == ["order"]:
        print(json.dumps(order, indent=1))
        return
    out = ROOT / "reports" / "results" / "pick_order.json"
    if out.exists():
        raise SystemExit(f"This test has already been run: {out}. It runs once, so the answer can't be picked from several tries.")
    r = study(load().join(lane_order(kept(usable(raw))), on="gameid"))
    out.write_text(json.dumps({"draft order": order, **r}, indent=1) + "\n", encoding="utf-8")
    for y, o in order.items():
        print(f"{y}: {o['with the full order']:,} of {o['games']:,} games have the full draft order, {o['kept']:,} kept.")
    print(say(r))


if __name__ == "__main__":
    main()
