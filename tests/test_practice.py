"""Checks on the practice loop with made-up games where the answer is known."""


import numpy as np
import pytest

from flexreview import practice as p


def game(day: int, cs: float, names: str = "abcde", subs: tuple = ()) -> dict:
    frames = [[[None, None, 500, 0, cs * m / 15 if i in (0, 1, 2, 3) else 1] for i in range(10)] for m in range(21)]
    return {"frames": frames, "kills": [], "towers": [], "monsters": [], "info": {"blue": True, "date": day, "names": list(names), "roster": [n not in subs for n in names]}}


def run(before: float, after: float, names: str = "abcde", n: int = 20) -> dict:
    rng = np.random.default_rng(1)
    old = [game(d, before + rng.normal(0, 8)) for d in range(60)]
    rule, base = p.freeze(old, "cs15", 1000)
    return p.progress(rule, base, old + [game(2000 + d, after + rng.normal(0, 8), names) for d in range(n)])


def test_a_clear_change_is_called_and_no_change_is_not():
    assert [run(100, x)["verdict"] for x in (112, 100, 88)] == ["improved", "no clear change", "worse"]


def test_no_verdict_before_game_20_and_later_games_do_not_count():
    early = run(100, 130, n=19)
    assert (early["verdict"], early["played"]) == (None, 19) and "verdict comes after game 20" in p.sentence(early)
    assert run(100, 112, n=30)["played"] == 20


def test_fewer_deaths_counts_as_better():
    for change, verdict in ((-2, "improved"), (2, "worse")):
        base = {"habit": "deaths15", "usual": {"*|0": 3.0}, "before": [0.1, -0.1] * 20}
        rule = {"habit": "deaths15", "name": "x", "started": 0, "practice_games": 20, "now": 3, "target": 2, "fingerprint": p.hashlib.sha256(p.json.dumps(base, sort_keys=True).encode()).hexdigest()}
        p_rows, p.rows = p.rows, lambda g, h, change=change: [("a", 0, 3 + change + g["x"])]
        try:
            assert p.progress(rule, base, [{"info": {"date": 1}, "x": 0.1 * (-1) ** i} for i in range(20)])["verdict"] == verdict
        finally:
            p.rows = p_rows


def test_the_written_rule_matches_the_direction_of_the_habit(monkeypatch):
    monkeypatch.setattr(p, "rows", lambda g, habit: [("a", 0, float(g["info"]["date"] % 3))])
    rule = {h: p.freeze([game(d, 100) for d in range(60)], h, 1000)[0] for h in p.HABITS}
    assert "above zero improved" in rule["cs15"]["verdict_rule"] and "below zero improved" in rule["deaths15"]["verdict_rule"]


def test_a_different_lineup_is_not_mistaken_for_a_change():
    old = [game(d, 130 if d % 2 else 80, "abcde" if d % 2 else "vwxyz") for d in range(60)]
    rule, base = p.freeze(old, "cs15", 1000)
    after = p.progress(rule, base, [game(2000 + d, 130) for d in range(20)])  # only the strong farmers play, at their usual
    assert after["change"] < 6 and after["level"] == pytest.approx(130)  # the plain average rose by 25


def test_subs_are_left_out_and_a_changed_baseline_is_noticed():
    assert [n for n, *_ in p.rows(game(1, 100, subs=("b",)), "cs15")] == ["a", "c", "d"]
    rule, base = p.freeze([game(d, 100 + d % 3) for d in range(60)], "cs15", 1000)
    base["before"][0] += 1
    with pytest.raises(SystemExit):
        p.progress(rule, base, [])


def test_the_committed_rule_names_nobody():
    rule, _ = p.freeze([game(d, 100 + d % 3, ("Alice", "Bob", "Cat", "Dan", "Eve")) for d in range(60)], "cs15", 1000)
    assert not any(n in p.json.dumps(rule) for n in ("Alice", "Bob", "Dan", "Eve"))


def test_t_value_is_right():
    assert p.t95(20) == pytest.approx(2.086, abs=0.01) and p.t95(40) == pytest.approx(2.021, abs=0.01)
