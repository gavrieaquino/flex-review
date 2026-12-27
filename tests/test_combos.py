"""The combos test has to find team effects that are real, stay quiet when there are none, and treat both sides alike."""

import numpy as np
import pytest

from flexreview.research import combos

NAMES = [f"c{i:02d}" for i in range(30)]
INFO = {c: {"tank": i % 4 == 0, "control": i % 5} for i, c in enumerate(NAMES)}
FAR = {c: i % 2 == 0 for i, c in enumerate(NAMES)}


def games(n, effect, rng, kind="pairs"):
    t = np.array([rng.permutation(30)[:10] for _ in range(n)])
    true = np.random.default_rng(7).normal(0, effect, 31 * 31)
    if kind == "types":
        facts = combos.facts_of(NAMES, INFO, FAR, np.zeros(30) + np.arange(30) % 3, t)
        z = effect * combos.type_columns(t, facts)[:, 1]
    else:
        z = combos.score(*(combos.pair_ids if kind == "pairs" else combos.counter_ids)(t, 31), true)
    win = rng.random(n) < 1 / (1 + np.exp(-z))
    return [{"champs": [NAMES[i] for i in row], "win": bool(w), "minutes": float(m), "dealt": [[1000, 1000, 0]] * 10} for row, w, m in zip(t, win, rng.normal(30, 5, n))]


@pytest.mark.parametrize("kind", ["pairs", "counters", "types"])
def test_a_real_effect_is_found_and_only_by_its_own_question(kind):
    rng = np.random.default_rng(2)
    new, ours = games(9000, 0.3, rng, kind), games(3000, 0.3, rng, kind)
    extra, _ = combos.learn(new, ours, INFO, FAR)
    y, blocks = np.array([g["win"] for g in ours], dtype=float), combos.today(ours, INFO)
    assert combos.judge(extra[kind], y, blocks)["pass"]


def test_nothing_passes_on_noise():
    rng = np.random.default_rng(3)
    new, ours = games(6000, 0.0, rng), games(3000, 0.0, rng)
    extra, _ = combos.learn(new, ours, INFO, FAR)
    y, blocks = np.array([g["win"] for g in ours], dtype=float), combos.today(ours, INFO)
    assert not any(combos.judge(extra[k], y, blocks)["pass"] for k in extra)


def test_swapping_the_teams_flips_every_number():
    t = np.array([np.random.default_rng(4).permutation(30)[:10]])
    swapped = np.hstack([t[:, 5:], t[:, :5]])
    weight, facts = np.random.default_rng(5).normal(0, 1, 31 * 31), np.vstack([np.random.default_rng(6).normal(0, 1, (30, 4)), np.zeros(4)])
    assert np.allclose(combos.type_columns(t, facts), -combos.type_columns(swapped, facts))
    for find in (combos.pair_ids, combos.counter_ids):
        assert np.allclose(combos.score(*find(t, 31), weight), -combos.score(*find(swapped, 31), weight))
