"""Thrown leads, where we die, the replay and the pro twin, on small made-up games."""

import pytest

from flexreview.deaths import AREAS, area, data, deaths, shapes, spread, summary, turned
from flexreview.replay import replay
from flexreview.throws import count, first_wrong, slipped
from flexreview.twins import alike, twin

FAR, PIT = [13000, 13000, 0, 0, 0], [5000, 5000, 0, 0, 0]


def game(kills=(), monsters=(), towers=(), near_us=5, near_them=5, minutes=30):
    row = [PIT if i < near_us else FAR for i in range(5)] + [PIT if i < near_them else FAR for i in range(5)]
    return {"frames": [row] * (minutes + 1), "kills": list(kills), "monsters": list(monsters), "towers": list(towers)}


def kill(t, killer, victim, helpers=(), x=5000, y=5000):
    return [t, killer, victim, list(helpers), x, y]


def test_the_last_position_is_no_lead():
    assert slipped([50, 80, 60, 75, 40, 0]) == 3 and slipped([50, 60, 70, 100]) is None


WC = [50] * 10 + [75] + [60] * 5 + [40] * 15


@pytest.mark.parametrize(("g", "kind"), [
    (game([kill(610, 6, 1)]), "even"),
    (game([kill(610, 6, 1)], near_us=1), "short"),
    (game([kill(610, 6, 1, [7])], near_us=1), "alone"),
    (game([kill(610, 1, 6), kill(615, 6, 1)]), "slow"),  # one for one is not a lost fight
    (game([kill(610, 6, 1), kill(640, 1, 6)]), "even"),  # 30 seconds apart is two fights
    (game([kill(700, 6, 1)], [[650, 200, "DRAGON"]]), "objective"),
    (game([kill(700, 6, 1)], [[650, 100, "DRAGON"]]), "even"),  # our own dragon is not a mistake
    (game([kill(700, 6, 1)], towers=[[620, 200, "MID_LANE", "OUTER_TURRET"]]), "tower"),
    (game([kill(500, 6, 1), kill(1000, 6, 1)]), "slow"),  # before the lead slipped, and after it was gone
])
def test_the_first_thing_that_went_wrong(g, kind):
    assert first_wrong(g, 0, WC, slipped(WC))[0] == kind


def test_both_sides_are_counted_alike():
    blue, red = game([kill(610, 6, 1)]), game([kill(610, 1, 6)])
    a, b = count([(blue, 0, WC, False)]), count([(red, 5, WC, False)])
    assert a == b and a["leads"] == 1 and a["held"] == 0 and a["starts"]["even"] == 1
    assert count([(blue, 0, WC, True)])["held"] == 1


def test_red_side_is_mirrored_and_keeps_its_lanes():
    assert area(1000, 9000) == "top|ours" and area(*turned(5850, 13850, 5)) == "top|ours"
    assert area(500, 500) == area(*turned(14300, 14300, 5)) == "base|ours" and area(9866, 4414) == "river|lower" and area(5007, 10471) == "river|upper"
    assert set(shapes()) == set(AREAS) and all(shapes().values())


def test_shares_and_their_error():
    p, e = spread([(5, 5), (0, 5)])
    assert p == 0.5 and e == pytest.approx(50**0.5 / 2 / 10 * 1, rel=0.01)  # one game all in, one all out
    assert spread([(0, 20)])[1] > 0


def test_only_clear_gaps_are_colored():
    d = {"g": game([kill(100 + 30 * i, 6, 1, x=1000, y=9000) for i in range(20)]), "us": 0}
    pros = summary([{"key": "top|lane", "n": 10, "alone": 0, "areas": {"mid|ours": 10}}] * 100)
    found = data([d] * 30, pros)["maps"]["top|lane"]
    assert {m["area"]: m["us"] for m in found["marks"]} == {"top|ours": 100, "mid|ours": 0}
    same = data([d] * 30, summary(deaths(d["g"], 0) * 100))["maps"]["top|lane"]
    assert same["marks"] == [] and same["n"] == 600 and data([d], None) is None


def test_the_replay_puts_us_first():
    r = replay(game([kill(65, 1, 6), kill(70, 0, 7)], [[90, 200, "DRAGON"]]), 5, 1790)
    assert r["kills"][0][:3] == [65, 5, 0] and r["kills"][1][1] == -1 and r["took"] == [[90, 1, "dragon"]]
    assert len(r["at"]) == 31 and len(r["at"][0]) == 20 and r["end"] == 1790 and all(0 <= v <= 1000 for f in r["at"] for v in f)


def test_a_twin_plays_our_champion_and_leans_the_same_way():
    us = (30, {"cs": 0.5, "deaths": -0.4, "vision": 0.1})
    pros = [{"name": "Close", "team": "A", "role": "top", "games": 40, "style": us[1], "champs": {"jax": 2}},
            {"name": "Next", "team": "B", "role": "top", "games": 40, "style": {"cs": 0.4, "deaths": -0.3, "vision": -0.2}, "champs": {"jax": 5}},
            {"name": "New", "team": "C", "role": "top", "games": 5, "style": us[1], "champs": {"jax": 5}},
            {"name": "Mid", "team": "D", "role": "mid", "games": 40, "style": us[1], "champs": {"jax": 9}}]
    t = twin("Ann", "top", us, [("jax", "Jax"), ("kayle", "Kayle")], pros)
    assert t["pro"]["name"] == "Next" and t["alike"] == ["farm more", "die less"] and t["watch"] == [{"champ": "Jax", "pro": {"name": "Next", "team": "B", "games": 5}}, {"champ": "Kayle", "pro": None}]
    assert twin("Ann", "top", (9, us[1]), [], pros) is None
    assert "farm more" not in alike({"cs": 1.0, "vision": 1.0}, {"cs": 1.0, "vision": 1.0}, "sup")
