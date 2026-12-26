"""Checks on the farm measures with made-up games."""

import numpy as np

from flexreview.farm import farm, usual_cs
from flexreview.research.farm import effect, judge, questions, shares, usual

ROW = [0, 20, 60, 100, 140, 180, None, None, None]
FACTS = {"cs": {**{f"{i}|*": [8 * m for m in (0, 5, 10, 15, 20, 25, 30, 35, 40)] for i in range(4)}, "0|kayle": ROW}, "rate": {"0|kayle": [x / 50 for x in range(101)]}}


def test_usual_farm():
    assert usual_cs(FACTS, 0, "kayle", 12.5) == 80 and usual_cs(FACTS, 0, "kayle", 27) == 216 and usual_cs(FACTS, 1, "x", 44) == 352 and usual_cs({"cs": {}}, 0, "x", 5) is None


def test_taking_from_team_mates_is_told_from_extra_farm():
    champs = ["kayle", "a", "b", "c", "d"]
    a = farm([200, 140, 150, 145, 20], [10_000] * 5, [15_000] * 5, champs, 20, FACTS)
    assert (a[0]["over"], a[0]["mates"], a[0]["kind"], a[0]["damage"]) == (60, -45, "cost", 75) and a[4] is None and a[1]["kind"] == "short" and a[1]["damage"] is None
    b = farm([200, 165, 160, 158, 20], [10_000] * 5, [1000] * 5, champs, 20, FACTS)
    assert b[0]["kind"] == "extra" and b[0]["damage"] == 5 and b[1]["kind"] == "usual"


def made_up(weight: float, n: int = 4000) -> list[dict]:
    rng, out = np.random.default_rng(5), []
    for k in range(n):
        cs = np.array([140, 110, 150, 160, 20] * 2) + rng.normal(0, 15, 10)
        lead, s = rng.normal(0, 3), shares(cs)
        z = 0.3 * lead + weight * ((s[0] - s[5]) - 0)
        at = [lead, *rng.normal(0, 1, 6)]
        out.append({"date": k, "win": bool(rng.random() < 1 / (1 + np.exp(-z))), "champs": [f"c{i % 5}{rng.integers(3)}" for i in range(10)], "cs": [None] * 4 + [cs.tolist()] + [None] * 4, "at": at,
                    "damage": [30, 10, 20, 20, 5] * 2, "gold": [1] * 10})
    return out


def test_the_test_finds_a_planted_effect_and_nothing_else():
    r = judge(*questions(made_up(0.1)))
    assert r["top laner"]["pass"] and 8 < r["top laner"]["points"] < 17 and r["biggest damage dealer"]["points"] == r["top laner"]["points"]
    assert not any(x["pass"] for x in judge(*questions(made_up(0.0))).values())


def test_a_fact_that_never_varies_changes_nothing():
    at, extra, won = questions(made_up(0.1))
    flat = np.column_stack([at, np.zeros(len(at))])
    assert np.allclose(effect(flat, extra[:, 0], won), effect(at, extra[:, 0], won))


def test_usual_shares_and_the_error_size():
    got = usual([(0, "a", 10.0)] * 50 + [(0, "b", 30.0)] * 10)
    assert got[0, "a"] == 10 and (0, "b") not in got and abs(got[0, "*"] - 80 / 6) < 1e-9
    rng = np.random.default_rng(1)
    z = [w / se for _ in range(300) for w, se in [effect(rng.normal(size=(400, 2)), rng.normal(size=400), (rng.random(400) < 0.5).astype(float))]]
    assert 0.85 < np.std(z) < 1.15
