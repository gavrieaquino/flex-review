"""Checks on picking second in lane, with made-up games where the answer is known."""

import numpy as np
import polars as pl

import flexreview.research.pick_order as p
from flexreview.research.pro_levers import ROLES


def teams(blue: tuple[str, ...], red: tuple[str, ...], first: str = "Blue", game: str = "g", league: str = "A") -> list[dict]:
    """Two team rows. Each side gives its roles in the order they were picked; champions are named after side and role."""
    return [{"gameid": game, "league": league, "season": 2025, "side": s, "firstPick": int(s == first), **{r: f"{s}-{r}" for r in ROLES}, **{f"pick{i}": f"{s}-{r}" for i, r in enumerate(order, 1)}}
            for s, order in (("Blue", blue), ("Red", red))]


def games(n: int, gold: float, win: float, seed: int = 0) -> pl.DataFrame:
    """Random lane orders in the older seasons and the check season, with a planted effect of being picked later."""
    rng = np.random.default_rng(seed)
    year = np.where(np.arange(n) < n * 2 // 3, 2025, 2026)
    first = np.where((year == 2026) & (rng.random(n) < 0.4), -1.0, 1.0)
    second = {r: rng.choice([-1.0, 1.0], n, p=[0.5 - 0.1 * i, 0.5 + 0.1 * i]) for i, r in enumerate(p.LANES)}
    net, elo = sum(second.values()), rng.normal(0, 0.5, n)
    shared = rng.normal(0, 300, n)  # the three lanes of a game move together
    pick = {k: [f"c{c}" for c in rng.integers(0, 12, n)] for r in p.LANES for k in (r, f"{r}_red")}
    return pl.DataFrame({"gameid": [f"g{i}" for i in range(n)], "series": [f"s{i // 2}" for i in range(n)], "year": year, "first": first, "elo": elo, "net": net, **{f"second_{r}": v for r, v in second.items()}, **pick,
                         **{f"gold15_{r}": gold * second[r] + 200 * i + 300 * elo + 50 * first + shared + rng.normal(0, 600, n) for i, r in enumerate(p.LANES)},
                         "result": (rng.random(n) < 1 / (1 + np.exp(-(win * net + elo + 0.1 * first)))).astype(float)})


def test_slots_are_right_for_both_teams():
    assert [p.slot(1, i) for i in range(1, 6)] == [1, 4, 5, 8, 9] and [p.slot(0, i) for i in range(1, 6)] == [2, 3, 6, 7, 10]
    order = ("mid", "jng", "top", "sup", "bot")
    for first, sign in (("Blue", 1), ("Red", -1)):  # same order on both sides: picks 1, 4, 5, 8, 9 against 2, 3, 6, 7, 10
        g = p.lane_order(p.usable(pl.DataFrame(teams(order, order, first)))).row(0, named=True)
        assert (g["second_mid"], g["second_top"], g["second_bot"]) == (-sign, -sign, -sign) and g["first"] == sign and g["net"] == -3 * sign
    g = p.lane_order(p.usable(pl.DataFrame(teams(("jng", "top", "mid", "sup", "bot"), ("bot", "top", "jng", "sup", "mid"))))).row(0, named=True)
    assert (g["second_top"], g["second_mid"], g["second_bot"], g["net"]) == (1, -1, 1, 1)  # 4 against 3, 5 against 10, 9 against 2


def test_drafts_listed_by_role_or_incomplete_are_dropped():
    real, mixed = ("mid", "jng", "top", "sup", "bot"), ("bot", "sup", "jng", "top", "mid")
    rows = [t for i in range(30) for t in teams(real, mixed, game=f"a{i}")] + teams(ROLES, ROLES, game="a30") + teams(ROLES, real, game="a31")
    rows += [t for i in range(9) for t in teams(real, mixed, game=f"b{i}", league="B")] + teams(ROLES, ROLES, game="b9", league="B")
    rows += [{**t, "pick3": None} if t["side"] == "Red" else t for t in teams(real, mixed, game="c", league="C")]
    left = set(p.kept(p.usable(pl.DataFrame(rows)))["gameid"])
    assert left == {f"a{i}" for i in range(30)} | {"a31"}


def test_a_planted_effect_is_found():
    r = p.study(games(12000, 80, 0.15))
    assert r["gold at 15"]["pass"] and abs(r["gold at 15"]["fit"]["effect"] - 80) < 20
    assert r["winning"]["pass"] and abs(r["winning"]["fit"]["effect"] - 0.15) < 0.05
    extra = r["descriptive only"]
    assert abs(extra["champion strength controlled, gold at 15"]["fit"]["effect"] - 80) < 20 and all(abs(extra["each lane, gold at 15"][k]["fit"]["effect"] - 80) < 35 for k in p.LANES)
    assert "Passes" in p.say(r)


def test_no_effect_is_not_found():
    for seed in range(3):
        r = p.study(games(12000, 0, 0, seed + 1))
        assert not r["gold at 15"]["pass"] and not r["winning"]["pass"]


def test_the_check_season_must_agree_at_half_the_size():
    fit = {"effect": -40, "low": -60, "high": -20}
    assert p.passes(fit, {"effect": -20}) and not p.passes(fit, {"effect": -19}) and not p.passes(fit, {"effect": 40})
    assert not p.passes({"effect": 10, "low": -1, "high": 21}, {"effect": 10})
