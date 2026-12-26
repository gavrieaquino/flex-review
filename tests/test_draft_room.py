"""Checks on the draft room's numbers with made-up drafts."""

import numpy as np
import pytest

from flexreview.research.draft_room import CHECKS, build, chance, honesty, judge_again, judge_mastery, learn_mastery, mark, ours, own_side, shrink

NAMES = [f"c{i}" for i in range(20)]
INFO = {c: {"tank": i % 5 == 0, "control": 1} for i, c in enumerate(NAMES)}


def drafts(n: int, strong: float, seed: int = 1) -> list[dict]:
    """c0 is worth `strong` on the log-odds scale. Seat i is played by champions i, i+5, i+10 and i+15."""
    luck, out = np.random.default_rng(seed), []
    for t in range(n):
        champs = [""] * 10
        for i in range(5):
            champs[i], champs[i + 5] = (NAMES[i + 5 * k] for k in luck.choice(4, 2, replace=False))
        z = strong * ((champs[0] == "c0") - (champs[5] == "c0"))
        out.append({"date": t, "win": bool(luck.random() < 1 / (1 + np.exp(-z))), "champs": champs, "dealt": [[100, 90, 0]] * 10})
    return out


@pytest.fixture(scope="module")
def room() -> dict:
    return build(drafts(3000, 0.8), INFO, CHECKS)


def test_a_strong_champion_raises_the_chance_and_the_sides_mirror(room):
    blue, red = NAMES[:5], NAMES[5:10]
    assert chance(room, blue, red) > chance(room, [NAMES[10], *NAMES[1:5]], red) + 0.05
    level = {**room, "side": 0.0}
    assert chance(level, blue, red) == pytest.approx(1 - chance(level, red, blue)) and chance(level, [None] * 5, [None] * 5) == 0.5


def test_unfinished_teams_count_as_usual(room):
    for k in CHECKS:
        assert mark(room, k, [None] * 5) == room["checks"][k]["often"]
    assert mark(room, "role", [NAMES[1], None, None, None, None]) == 1 and mark(room, "role", NAMES[:5]) == 0
    assert mark(room, "front line", NAMES[:5]) == 0 and mark({**room, "champs": {**room["champs"], "c0": {**room["champs"]["c0"], "tank": False}}}, "front line", NAMES[:5]) == 1


def test_shrinking_is_strong_when_nothing_is_real():
    assert shrink(drafts(3000, 0.0), INFO) < 0.6 and 0.7 < shrink(drafts(3000, 0.8), INFO) < 1.3


def test_an_overconfident_percentage_is_caught():
    p, luck = np.linspace(0.3, 0.7, 4000), np.random.default_rng(2)
    assert honesty(p, (luck.random(4000) < p).astype(float))["honest"]
    assert not honesty(p, (luck.random(4000) < 0.5).astype(float))["honest"]


def test_the_second_try_only_passes_on_something_real():
    assert judge_again(drafts(8000, 0.8), INFO)["pass"] and not judge_again(drafts(8000, 0.0), INFO)["pass"]


def with_mastery(n: int, effect: float, seed: int = 4) -> list[dict]:
    """Drafts where each step of ten in a team's average mastery is worth `effect`. Points are saved after the game, 700 later."""
    luck, out = np.random.default_rng(seed), drafts(n, 0.0, seed)
    for d in out:
        pts = 10 ** luck.uniform(3.5, 5.5, (2, 5))
        z = effect * (np.log10(1000 + pts[0]).mean() - np.log10(1000 + pts[1]).mean())
        d["win"], d["players"] = bool(luck.random() < 1 / (1 + np.exp(-z))), [[float(p) + 700, 200] for p in pts.ravel()]
    return out


def test_mastery_passes_when_real_and_its_size_is_found(room):
    level = {**room, "side": 0.0, "usual": [0.0] * 5, "checks": {}, "champs": {c: {**v, "power": 0.0} for c, v in room["champs"].items()}}
    ds = with_mastery(6000, 1.5)
    assert judge_mastery(ds, level, (700, 700))["pass"]
    y = np.array([d["win"] for d in ds], dtype=float)
    m = learn_mastery(*own_side(ds, (700, 700)), np.zeros(len(y)), y)
    assert 1.1 < m["weight"] < 1.8
    known = {"mastery": m}
    assert ours(known, [None] * 5) == 0 and ours(known, [200000] * 5) > 0 > ours(known, [0] * 5)
    assert ours(known, [200000, None, None, None, None]) == pytest.approx(ours(known, [200000] * 5) / 5, rel=0.1)


def test_mastery_noise_does_not_look_useful(room):
    r = judge_mastery(with_mastery(6000, 0.0), room, (700, 700))
    assert not r["mastery adds"]["pass"]
