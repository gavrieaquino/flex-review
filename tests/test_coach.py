"""Checks on the decision coach with made-up games where the right answer is known."""

import json

import numpy as np
import pytest
import torch

from flexreview.research import coach as c

torch.set_num_threads(1)  # small networks run faster without sharing work out


def game(minutes: int = 20, lead: float = 0, kills: tuple = (), towers: tuple = (), monsters: tuple = (), date: int = 1, win: bool = True) -> dict:
    frames = [[[2000 + 100 * i, 3000, 500 + m * 300 + (lead * m if i < 5 else 0), m * 400, m * 6] for i in range(10)] for m in range(minutes + 1)]
    return {"info": {"date": date, "win": win, "minutes": minutes}, "frames": frames, "kills": [list(k) for k in kills], "towers": [list(t) for t in towers], "monsters": [list(m) for m in monsters],
            "inhibitors": [], "kill_gold": [[k[0], k[2], 300, 0] for k in kills]}


KILL = (330.0, 6, 1, [7, 8], 100, 100)


def player(x: np.ndarray, i: int) -> np.ndarray:
    return x[:10 * c.P].reshape(10, c.P)[i]


def test_a_death_counts_from_that_second_until_they_are_back():
    before, just, later = c.moments(game(kills=(KILL,)), [329.9, 330.0, 420.0])
    assert (player(before, 0)[6], player(just, 0)[6], player(later, 0)[6]) == (0, 1, 0)
    assert player(just, 0)[7] == pytest.approx(c.respawn(2000, 330) / 60)
    assert player(just, 5)[0] - player(before, 5)[0] == pytest.approx(0.3, abs=1e-5)  # the killer is paid at once
    assert player(just, 6)[0] - player(before, 6)[0] == pytest.approx(0.075, abs=1e-5)  # helpers share half the bounty


def test_a_moment_never_uses_anything_later():
    full = game(20, 50, (KILL, (700.0, 1, 6, [], 0, 0)), ((800.0, 100, "MID_LANE", "OUTER_TURRET"),), ((900.0, 200, "DRAGON"),))
    cut = {**full, "frames": full["frames"][:12], "kills": full["kills"][:1], "towers": [], "monsters": []}
    assert np.array_equal(c.moments(full, [200, 400, 690]), c.moments(cut, [200, 400, 690]))


def test_kill_gold_is_not_counted_twice_once_the_next_frame_has_it():
    assert player(c.moments(game(kills=(KILL,)), [360.0])[0], 5)[0] == pytest.approx(0.5 + 6 * 0.3)


def team(x: np.ndarray, side: int) -> list:
    return x[10 * c.P + side * c.T:10 * c.P + (side + 1) * c.T].tolist()


def test_buffs_and_nexus_towers_run_out_and_the_fifth_dragon_is_elder():
    dragons = tuple((300.0 * k, 100, "DRAGON") for k in range(1, 5))
    g = game(40, 0, (), ((1500.0, 100, "MID_LANE", "NEXUS_TURRET"),), (*dragons, (1600.0, 200, "DRAGON"), (1600.0, 100, "BARON_NASHOR")))
    on, off = c.moments(g, [1601.0, 1790.0])
    assert team(on, 0) == [1, 0, 4, 0, 0, 1, 0] and team(on, 1) == [0, 0, 0, 0, 0, 0, 1]
    assert team(off, 0) == [0, 0, 4, 0, 0, 0, 0] and team(off, 1) == [0] * 7
    assert [k for _, k, *_ in c.plays(g)][-2:] == ["Elder Dragon", "Baron"]


def race(strength: float, n: int = 40000, seed: int = 4) -> dict:
    """Plays where the exact chance is known and the side ahead gains 80% of the time, as with Baron. Strength 1 is a perfect model."""
    rng = np.random.default_rng(seed)
    lead = rng.normal(0, 1, n)
    up = rng.random(n) < np.where(lead > 0, 0.8, 0.2)
    after = lead + np.where(up, 0.5, -0.5)
    won = rng.random(n) < c.sigmoid(after)
    rows = [(0 if u else 1, bool(w), np.array([b]), np.array([a])) for u, w, b, a in zip(up, won, lead, after)]
    real, c.chance = c.chance, lambda model, which, x: c.sigmoid(strength * x[:, 0])
    try:
        return c.price_check({}, "simple", rows)
    finally:
        c.chance = real


def test_a_perfect_model_passes_the_price_check_and_an_overconfident_one_does_not():
    good, bad = race(1), race(2.5)
    assert good["pass"] and good["price"] > 5 and max(map(abs, good["off"])) < 1.5
    assert not bad["pass"] and bad["off"][0] > 3 > -3 > bad["off"][1]  # too sure when ahead, too gloomy when behind


def test_rare_plays_get_a_mark_that_allows_for_luck():
    rare = [race(1, 460, s) for s in range(40)]
    assert sum(r["pass"] for r in rare) >= 35 and all(r["mark"] > 3 for r in rare)  # a flat 3 points would fail many of these perfect models
    assert race(1)["mark"] == 3 and not race(2.5, 460)["pass"]


def test_swapping_twice_changes_nothing_and_the_side_flips():
    x = c.moments(game(20, 50, (KILL,)), [100, 340, 600])
    assert np.allclose(c.swap(c.swap(x)), x, atol=1e-6) and (c.swap(x)[:, -1] == -1).all()
    assert c.swap(x)[1].reshape(-1)[5 * c.P + 6] == 1  # blue's dead top laner is now on the other team


def test_plays_name_the_side_that_gained():
    g = game(20, 0, (KILL, (950.0, 1, 6, [], 0, 0)), ((700.0, 200, "TOP_LANE", "OUTER_TURRET"), (800.0, 100, "TOP_LANE", "OUTER_TURRET")), ((1000.0, 200, "BARON_NASHOR"),))
    assert [(k, s) for _, k, s, *_ in c.plays(g)] == [("death before 15", 1), ("first tower", 1), ("other tower", 0), ("death after 15", 0), ("Baron", 1)]


def made_up(n: int, seed: int) -> tuple:
    """Moments where the true chance depends on gold, and far more so late: a rule the simple model can also learn."""
    rng = np.random.default_rng(seed)
    x = np.zeros((n, c.SIZE), dtype=np.float32)
    x[:, -2], x[:, -1] = rng.uniform(0.1, 1.2, n), 1
    q = x[:, :10 * c.P].reshape(n, 10, c.P)
    q[:, :, 0] = 5 + rng.normal(0, 0.4, (n, 10))
    truth = c.sigmoid((q[:, :5, 0].sum(1) - q[:, 5:, 0].sum(1)) * 1.5 * x[:, -2])
    return x, (rng.random(n) < truth).astype(np.float32), np.arange(n), truth


def test_both_models_find_a_known_answer_and_swap_to_the_opposite():
    x, y, g, _ = made_up(12000, 1)
    vx, vy, vg, truth = made_up(3000, 2)
    weights, mean, std, *_ = c.fit_network(x, y, c.even(g), vx, vy, vg, 32, 0.1, 0, epochs=12, batch=128)
    m = {"simple": c.fit_simple(x, y, c.even(g)), "nets": [{"hidden": 32, "weights": weights, "mean": mean, "std": std}]}
    for k, off in (("simple", 0.02), ("network", 0.06)):
        p = c.chance(m, k, vx)
        assert np.abs(p - truth).mean() < off
        assert np.allclose(p + c.chance(m, k, c.swap(vx)), 1, atol=1e-5)


def test_prices_that_are_wrong_fail_the_check():
    x, y, g, _ = made_up(4000, 3)
    m = {"simple": c.fit_simple(x, y, c.even(g))}
    m["nets"] = None
    real, c.network_logit = c.network_logit, lambda nets, a: c.simple_inputs(a) @ m["simple"]
    try:
        fair = {"dragon": [(0, bool(w), a, a) for a, w in zip(x, y)]}
        rigged = {"dragon": [(0, True, a, a) for a in x]}  # the side always won, the model says about half
        assert c.judge(m, (x, y, g), (x, y, g), fair)["simple"]["C"]["dragon"]["pass"]
        r = c.judge(m, (x, y, g), (x, y, g), rigged)
        assert not r["simple"]["C"]["dragon"]["pass"] and r["use"] == "none" and not r["A"]["pass"]  # a tie is not a win for the network
        json.dumps(r)  # the result has to save
    finally:
        c.network_logit = real


def test_the_newest_games_are_kept_for_the_final_check(monkeypatch):
    for k, v in (("LEARN", 5), ("TUNE", 2), ("CHECK", 3)):
        monkeypatch.setattr(c, k, v)
    a, b, last = c.split([(d, 1, d) for d in range(12)])
    assert (a[0][0], b[0][0], [d for d, *_ in last]) == (2, 7, [9, 10, 11])
    with pytest.raises(SystemExit):
        c.split([(d, 1, d) for d in range(9)])


def test_the_final_check_cannot_be_opened_twice(monkeypatch, tmp_path):
    (tmp_path / "r.json").write_text("{}")
    monkeypatch.setattr(c, "RESULT", tmp_path / "r.json")
    for word in ("test", "train"):
        monkeypatch.setattr(c.sys, "argv", ["coach.py", word])
        with pytest.raises(SystemExit):
            c.main()


def test_games_saved_without_kill_gold_are_skipped_and_the_rest_come_back_whole(monkeypatch, tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    old = {k: v for k, v in game(date=5).items() if k != "kill_gold"}
    with c.gzip.open(raw / "part_00001.jsonl.gz", "wt", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(g) for g in (old, game(12, date=9, win=False), game(20, date=7))))
    monkeypatch.setattr(c, "RAW", raw)
    monkeypatch.setattr(c, "CACHE", tmp_path / "cache")
    c.prepare()
    games = c.index()
    assert games == [(7, 1, 2), (9, 1, 1)]
    x, y, g = c.load(games[:1], "marks")
    assert len(x) == 17 and (y == 1).all() and len(set(g)) == 1
