"""Checks on lane matchups and blind pick safety with made-up games where the answer is known."""

import numpy as np
import pytest

import flexreview.research.draft as d
import flexreview.research.matchups as m


def games(n: int, rule, seed: int = 0) -> list[dict]:
    """Each role has its own eight champions, and the first of the eight is rare. `rule` gives blue's log-odds from the ten champions."""
    rng, out = np.random.default_rng(seed), []
    share = np.array([0.01] + [0.99 / 7] * 7)
    for k in range(n):
        lanes = [rng.choice(8, 2, replace=False, p=share) for _ in range(5)]
        picks = [f"c{s * 8 + lanes[s][side]}" for side in (0, 1) for s in range(5)]
        out.append({"date": k, "win": bool(rng.random() < d.sigmoid(np.array(rule(picks)))), "champs": picks})
    return out


def counter(p: list[str]) -> float:
    """c1 beats c2 in top lane by about 27 points, and c10 beats c11 in the jungle."""
    return 1.2 * ((p[0], p[5]) == ("c1", "c2")) - 1.2 * ((p[5], p[0]) == ("c1", "c2")) + 1.2 * ((p[1], p[6]) == ("c10", "c11")) - 1.2 * ((p[6], p[1]) == ("c10", "c11"))


@pytest.fixture(scope="module")
def found() -> tuple[dict, dict]:
    return m.run(games(10000, counter), 2000)


def test_planted_matchups_are_found(found):
    table, result = found
    assert table["pass_matchups"] and result["matchups"]["high"] < 0
    best = sorted(table["pairs"], key=lambda k: -table["pairs"][k]["points"])[:2]
    assert set(best) == {"0|c1|c2", "1|c10|c11"} and all(table["pairs"][k]["low"] > 0 for k in best)
    assert table["blind"]["0|c2"]["cost"] < table["blind"]["0|c4"]["cost"] < 0.5


def test_y_into_x_is_minus_x_into_y(found):
    pairs = found[0]["pairs"]
    for k, v in pairs.items():
        i, a, b = k.split("|")
        w = pairs[f"{i}|{b}|{a}"]
        assert (v["points"], v["low"], v["high"], v["games"]) == (-w["points"], -w["high"], -w["low"], w["games"])


def test_rare_pairs_are_used_but_not_listed(found):
    table, result = found
    assert "0|c0|c1" not in table["pairs"] and "0|c1|c3" in table["pairs"] and min(v["games"] for v in table["pairs"].values()) >= 50
    assert result["pairs seen"] > result["pairs with enough games"] == len(table["pairs"]) / 2


def test_nothing_is_shown_when_nothing_is_there():
    table, result = m.run(games(10000, lambda p: 0.0, 1), 2000)
    assert table == {"pass_strength": False, "pass_matchups": False, "pairs": {}, "blind": {}}
    assert not result["matchups"]["pass"]


def test_each_part_is_shown_only_if_its_own_test_passed():
    table, _ = m.run(games(10000, lambda p: 0.8 * (("c1" in p[:5]) - ("c1" in p[5:])), 2), 2000)
    assert table["pass_strength"] and not table["pass_matchups"] and table["pairs"] == {}
    assert table["blind"]["0|c1"]["low"] > 5 and all(v["cost"] is None for v in table["blind"].values())


def test_the_summary_names_no_champion(found):
    assert "c1" not in str(found[1]) and "|" not in str(found[1])


def test_a_mirror_counts_for_nothing():
    pairs, pid, sign = m.lanes([{"champs": ["a", "b", "c", "d", "e", "a", "z", "c", "a", "f"]}])
    assert sign[0].tolist() == [0, 1, 0, -1, 1] and pairs[pid[0, 3]] == (3, "a", "d")
    eff, n = m.effects(pid, sign, np.array([0.5]), 50, len(pairs))
    assert n[pid[0, 0]] == 0 and eff[pid[0, 0]] == 0 and eff[pid[0, 3]] < 0 < eff[pid[0, 1]]


def test_the_newest_games_choose_nothing():
    """Changing the results of the newest games must leave the pull and the effects alone."""
    g = games(4000, counter, 3)
    _, pid, sign = m.lanes(g)
    y, even = np.array([v["win"] for v in g], dtype=float), np.zeros(len(g))
    other = np.concatenate([y[:3000], 1 - y[3000:]])
    a, b = (m.study(pid, sign, v, 3000, even, even, pid.max() + 1, (0.0, 1.0, 1.0)) for v in (y, other))
    assert a["pull"] == b["pull"] and np.array_equal(a["eff"], b["eff"])


def test_the_worst_fifth_counts_the_border_opponent_in_part():
    assert m.worst(np.array([0.1, -0.2, -0.1]), np.array([80, 10, 10])) == pytest.approx(-0.15)
    assert m.worst(np.array([0.0, -0.2]), np.array([90, 10])) == pytest.approx(-0.1)


def test_ranges_hold_the_truth_and_the_cost_is_fair():
    sim = m.Simulation(games(10000, lambda p: 0.0, 4), 8000)
    r = m.summary([sim.once(4) for _ in range(15)])["all"]
    true, plain, _, drawn = r["cost"]
    assert r["covered"] > 0.9 and abs(drawn - true) < 1 and plain < true


def test_quick_weights_match_the_real_fit():
    g = games(3000, counter, 5)
    x, y = d.one_hot(g, [f"c{i}" for i in range(40)]), np.array([v["win"] for v in g], dtype=float)
    pen = np.full(41, 100.0)
    pen[-1] = 1e-6
    assert np.allclose(m.Quick(x, 100).fit(y), d.fit(x, y, pen)[0], atol=1e-3)


def test_it_refuses_to_run_early(monkeypatch, tmp_path):
    monkeypatch.setattr(m, "ranked", lambda: games(20, counter))
    monkeypatch.setattr(m, "ROOT", tmp_path)
    monkeypatch.setattr(m.sys, "argv", ["matchups"])
    with pytest.raises(SystemExit, match="the plan needs 20,000"):
        m.main()
    assert not list(tmp_path.iterdir())
