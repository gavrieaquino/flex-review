"""Checks on the pro ward maps with made-up wards."""

import numpy as np

from flexreview.research.bushes import patches
from flexreview.research.pro_wards import by_bush, name, one_map, placed, spots, stood
from flexreview.team_page import outlines


def test_only_known_wards_by_real_players_are_kept():
    def e(kind, who, t=61234):
        return {"type": "WARD_PLACED", "wardType": kind, "creatorId": who, "timestamp": t}

    tl = {"info": {"frames": [{"events": [e("CONTROL_WARD", 5), e("UNDEFINED", 5), e("YELLOW_TRINKET", 0), e("BLUE_TRINKET", 10), {**e("CONTROL_WARD", 5), "type": "WARD_KILL"}]}]}}
    assert placed(tl) == [[61.2, 5, "control"], [61.2, 10, "blue"]]


def test_a_position_must_be_close_in_time_and_not_the_final_one():
    frames = [[[m * 100 + p, 5] for p in range(10)] for m in range(4)]
    assert stood(frames, 121.5, 3) == (202, 5) and stood(frames, 57.2, 1) == (100, 5) and stood(frames, 65, 1) is None and stood(frames, 180, 1) is None


def test_places_are_named_from_our_side():
    assert name(3800, 7900, True) == "our blue buff" and name(3800, 7900, False) == "their blue buff" and name(9800, 4400, True) == "dragon"
    assert name(11020, 6980, False) == "our blue buff" and name(1500, 7000, True) == "top lane, our side" and name(13500, 9000, False) == "bot lane, our side" and name(10600, 2500, True) == "bot lane, our side" and name(5600, 3600, True) == "our jungle"


def test_the_busiest_spots_come_first_and_no_ward_counts_twice():
    rng = np.random.default_rng(1)
    pts = np.concatenate([rng.normal((3000, 11000), 100, (60, 2)), rng.normal((9800, 4400), 100, (30, 2)), rng.normal((13000, 3000), 100, (10, 2))])
    got = spots(pts, True)
    assert [(s["name"], s["share"]) for s in got[:2]] == [("river, top side", 60.0), ("dragon", 30.0)] and len(got) == 3 and sum(s["share"] for s in got) == 100


def test_wards_count_for_the_nearest_bush_in_range():
    bushes = [np.array([[5000.0, 5000], [5050, 5000]]), np.array([[6000.0, 5000]])]
    pts = np.array([[5100, 5000]] * 6 + [[5700, 5000]] * 3 + [[9800, 4400]] * 11, float)
    assert by_bush(pts, bushes).tolist() == [0] * 6 + [1] * 3 + [-1] * 11
    m = one_map(pts, True, bushes)
    assert m["bushes"] == {0: 30.0, 1: 15.0} and [(o["name"], o["share"]) for o in m["open"]] == [("dragon", 55.0)] and m["top"][0] == ["dragon", 55] and m["by_bush"] == 45


def test_touching_squares_are_one_bush_and_become_strips():
    assert patches({(1, 1), (2, 2), (9, 9)}) == [[(1, 1), (2, 2)], [(9, 9)]]
    assert outlines([[(1, 1), (2, 1), (4, 1), (1, 2)]]) == ["M1 297.6h2v1h-2zM4 297.6h1v1h-1zM1 296.6h1v1h-1z"]
