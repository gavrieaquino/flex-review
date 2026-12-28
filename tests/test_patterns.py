"""Checks on the patterns page with made-up games."""

import copy
from collections import Counter

import pytest

from flexreview.patterns import by_kind, clear, kept, last_week, loss_type, place, sessions, setups
from flexreview.timeline import PITS
from tests.test_review import game as made_up
from tests.test_team_page import DAY, data, game

FLAT = [50.0] * 31


def curve(**at: float) -> list[float]:
    wc = list(FLAT)
    for m, v in at.items():
        wc[int(m[1:]):] = [v] * (31 - int(m[1:]))
    return wc


@pytest.mark.parametrize(("wc", "barons", "want"), [
    (curve(m10=71, m20=20), [], "lead"), (curve(m10=70, m20=20), [], "slow"), (curve(m12=39), [1500], "early"), (curve(m12=39, m20=50, m22=10), [], "slow"),
    (curve(m22=20), [1290], "baron"), (curve(m22=20), [], "slow"), (curve(m22=20, m26=55, m27=10), [1290], "late"), (curve(m28=10), [], "late"), ([50.0, 45.0, 30.0], [], "early")])
def test_each_loss_gets_the_first_type_that_fits(wc, barons, want):
    assert loss_type(wc, barons) == want


def test_a_small_gap_is_not_called_clear():
    assert not clear(29, 51, 31, 58) and not clear(0, 5, 2, 5) and clear(40, 50, 10, 50) and not clear(1, 0, 1, 5)


def test_setups_mirror_red_side_around_the_pit():
    g = made_up()
    blue, red = setups(g, 0), setups(g, 5)
    assert [o["took"] for o in blue] == [True, False] and [o["took"] for o in red] == [False, True]
    assert all(b["gap"] == -r["gap"] for b, r in zip(blue, red))
    (x0, y0), m = PITS["DRAGON"], ((1250 - 15) // 60)
    for spot, there in zip(red[0]["spots"], red[0]["there"]):
        assert ((spot[0] - x0) ** 2 + (spot[1] - y0) ** 2 <= 3500**2) == there  # mirroring keeps the distance to the pit
    g["frames"][m][5][:2] = [14300, 14300]  # their fountain becomes the bottom left one
    x, y = setups(g, 5)[0]["spots"][0]
    assert x < 1500 and y < 1500 and setups(g, 5)[0]["places"][0] == "base"
    one = by_kind(blue)["DRAGON"]
    assert one["n"] == 1 and sum(one["places"].values()) == 5 and sum(o["n"] for o in one["took"].values()) == 1


def test_a_long_break_starts_a_new_session():
    at = [{"info": {"date": h * 3_600_000, "minutes": 30}} for h in (0, 1, 4.4, 7.9, 8.5)]
    assert sessions(at) == [[0, 1, 2], [3, 4]] and sessions([]) == []


def test_a_week_is_seven_days_up_to_the_newest_game():
    at = [{"info": {"date": d * DAY + DAY // 2, "minutes": 30}} for d in (0, 6, 7, 13, 14, 20)]
    assert last_week(at) == ([4, 5], [2, 3]) and last_week([]) == ([], [])


def test_only_what_repeats_in_most_games_is_kept():
    assert [x[0] for x in kept(Counter({"a": 3, "b": 2, "c": 1}), 4)] == ["a"]


def test_the_recap_matches_the_games():
    games = [game(n) for n in range(6)]
    for g in games[1:]:
        g["info"]["date"] = games[0]["info"]["date"] + DAY + games.index(g) * 2_400_000
    before = copy.deepcopy(games)
    d = data(games)
    p, by_id = d["patterns"], {g["id"]: g for g in d["games"]}
    assert games == before and [s["ids"] for s in p["sessions"]] == [[2, 3, 4, 5, 6], [1]]
    assert sum(x["count"] for x in p["losses"]) == d["record"]["losses"] and p["setups"] == []
    assert all(not by_id[g["id"]]["win"] for x in p["losses"] for g in x["games"])
    week = p["week"]
    assert (week["games"], week["wins"]) == (len(d["games"]), d["record"]["wins"]) and week["before"] == {"games": 0, "wins": 0}
    assert not any(n in str(week) for n in ("Ann", "Sub"))  # it goes to the group chat, so nobody is named
    for s in p["sessions"]:
        assert s["wins"] == sum(by_id[i]["win"] for i in s["ids"]) and "Sub" not in {x["name"] for x in s["players"]} and len(s["watch"]) <= 3
        for w in s["watch"]:
            swing = by_id[w["id"]]["swings"][w["swing"]]
            assert (swing["title"], swing["before"], swing["after"]) == (w["title"], w["before"], w["after"]) and w["after"] < w["before"]


def test_places():
    spots = {"base": (500, 500), "theirs": (14300, 14300), "top": (1500, 9000), "mid": (7400, 7400), "ours": (4000, 8000)}
    assert {k: place(*v, False) for k, v in spots.items()} == {k: k for k in spots} and place(7400, 7400, True) == "pit" and place(9000, 12000, False) == "theirs"
