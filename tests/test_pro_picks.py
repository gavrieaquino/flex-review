"""The pro test has to find a pro number that matters and stay quiet when it doesn't."""

import numpy as np

from flexreview.research import pro_picks


def made_up(effect: float, seed: int = 3, n: int = 5000):
    rng = np.random.default_rng(seed)
    names = [f"c{i}" for i in range(60)]
    pro = {c: (float(v), float(rng.normal())) for c, v in zip(names, rng.normal(0, 0.1, 60))}
    games = []
    for _ in range(n):
        champs = [names[i] for i in rng.permutation(60)[:10]]
        z = effect * (sum(pro[c][0] for c in champs[:5]) - sum(pro[c][0] for c in champs[5:]))
        games.append({"champs": champs, "win": bool(rng.random() < 1 / (1 + np.exp(-z))), "dealt": [[1000, 1000, 0]] * 10})
    return games, {c: {"tank": i % 3 == 0, "control": 1} for i, c in enumerate(names)}, pro


def test_a_real_pro_signal_is_found():
    r = pro_picks.judge(*made_up(1.5))
    assert r["pass"] and np.mean([w[0] for w in r["weights by block, per usual gap"]]) > 0


def test_noise_does_not_pass():
    assert not pro_picks.judge(*made_up(0.0))["pass"]


def test_pro_strength_holds_team_rating_level():
    # "good" is only played by the better team: with the rating held level it is no stronger than the rest.
    rng = np.random.default_rng(1)
    games, gap = [], []
    for _ in range(3000):
        g = rng.normal(0, 1)
        rest = [f"c{i}" for i in rng.permutation(30)[:9]]
        champs = ["good", *rest] if g > 0 else [*rest[:5], "good", *rest[5:]]
        games.append({"champs": champs, "win": bool(rng.random() < 1 / (1 + np.exp(-2 * g)))})
        gap.append(g)
    power = pro_picks.pro_numbers(games, np.array(gap), pro_picks.Counter({"good": 3000}))
    assert abs(power["good"][0]) < 0.2 and power["good"][1] > -0.01
