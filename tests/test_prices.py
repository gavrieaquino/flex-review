"""Checks on play prices with made-up games and a made-up win chance, so every answer can be worked out by hand."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import prices as pr
from coach import KINDS, P, T


def game(kills: tuple = (), towers: tuple = (), monsters: tuple = ()) -> dict:
    frames = [[[2000, 3000, 500 + m * 300, m * 400, m * 6] for _ in range(10)] for m in range(31)]
    return {"frames": frames, "kills": [list(k) for k in kills], "towers": [list(t) for t in towers], "monsters": [list(m) for m in monsters]}


def chance(x: np.ndarray) -> np.ndarray:
    """Blue's chance: half, 6 points for each dead player and 3 for each tower."""
    dead, towers = x[:, :10 * P].reshape(-1, 10, P)[:, :, 6], x[:, 10 * P:10 * P + 2 * T].reshape(-1, 2, T)[:, :, 0]
    return 0.5 + 0.06 * (dead[:, 5:].sum(1) - dead[:, :5].sum(1)) + 0.03 * (towers[:, 0] - towers[:, 1])


def death(price: float, victim: int = 1, sharers: tuple = (6,), sec: float = 600) -> dict:
    return {"second": sec, "kind": "death before 15", "side": 1 if victim <= 5 else 0, "price": price, "victim": victim, "sharers": list(sharers)}


BLUE_DIES, RED_DIES = (330.0, 6, 1, [7, 8], 0, 0), (1021.0, 2, 9, [], 0, 0)
RED_TOWER = (700.0, 200, "MID_LANE", "OUTER_TURRET")


def test_a_play_is_priced_for_the_side_that_gained():
    a, tower, b = pr.price_plays(game((BLUE_DIES, RED_DIES), (RED_TOWER,)), chance, KINDS)
    assert (a["second"], a["kind"], a["side"], a["victim"], a["sharers"]) == (330.0, "death before 15", 1, 1, [6, 7, 8])
    assert (b["second"], b["kind"], b["side"], b["victim"], b["sharers"]) == (1021.0, "death after 15", 0, 9, [2])
    assert (tower["kind"], tower["side"], tower["victim"], tower["sharers"]) == ("first tower", 1, None, [])
    assert [p["price"] for p in (a, tower, b)] == pytest.approx([6, 3, 6])


def test_the_model_is_asked_once_per_game():
    asked = []
    pr.price_plays(game((BLUE_DIES, RED_DIES), (RED_TOWER,)), lambda x: asked.append(len(x)) or chance(x), KINDS)
    assert asked == [6]


def test_kinds_that_failed_the_check_are_left_out():
    assert [p["kind"] for p in pr.price_plays(game((BLUE_DIES, RED_DIES), (RED_TOWER,)), chance, {"first tower"})] == ["first tower"]


def test_a_game_with_no_plays():
    assert pr.price_plays(game(), chance, KINDS) == []
    assert pr.player_lines([], 0) == [{"death": None, "kill": None}] * 5
    assert pr.team_costs([], 0) == {} and pr.season_costs([]) == []


def test_a_kill_is_split_equally_and_red_can_be_us():
    found = pr.price_plays(game((BLUE_DIES, RED_DIES)), chance, KINDS)
    blue, red = pr.player_lines(found, 0), pr.player_lines(found, 5)
    assert blue[0] == {"death": {"second": 330.0, "points": 6}, "kill": None}
    assert blue[1] == {"death": None, "kill": {"second": 1021.0, "points": 6}}
    assert [r["kill"] and r["kill"]["points"] for r in red] == [2, 2, 2, None, None]
    assert red[3]["death"] == {"second": 1021.0, "points": 6}


def test_an_execution_costs_the_victim_and_credits_nobody():
    found = pr.price_plays(game(((330.0, 0, 1, [], 0, 0),)), chance, KINDS)
    assert found[0]["sharers"] == [] and found[0]["price"] == pytest.approx(6)
    assert pr.player_lines(found, 0)[0]["death"]["points"] == 6
    assert all(r["kill"] is None for r in pr.player_lines(found, 5))


def test_the_cutoff_uses_the_price_before_rounding():
    assert pr.player_lines([death(1.9)], 0)[0]["death"] is None
    assert pr.player_lines([death(2.0)], 0)[0]["death"]["points"] == 2
    assert pr.player_lines([death(3.8, sharers=(6, 7))], 5)[0]["kill"] is None  # 1.9 each
    assert pr.player_lines([death(4.0, sharers=(6, 7))], 5)[0]["kill"]["points"] == 2


def test_only_the_biggest_play_is_shown():
    assert pr.player_lines([death(3, sec=400), death(7.4, sec=500), death(5, sec=600)], 0)[0]["death"] == {"second": 500, "points": 7}


def test_team_costs_flip_with_the_side():
    found = [death(5), death(3, victim=7, sharers=(1,)), death(1)]
    assert pr.team_costs(found, 0) == {"death before 15": {"net": -3, "gains": 3, "losses": 6}}
    assert pr.team_costs(found, 5) == {"death before 15": {"net": 3, "gains": 6, "losses": 3}}


def test_season_averages_count_games_without_the_play():
    a = {"dragon": {"net": -4, "gains": 0, "losses": 4}, "Baron": {"net": 2, "gains": 12, "losses": 10}}
    b = {"dragon": {"net": -2, "gains": 0, "losses": 2}}
    assert pr.season_costs([b, a]) == [{"kind": "Baron", "loss": 5, "games": 2}, {"kind": "dragon", "loss": 3, "games": 2}]


def test_sentences():
    assert pr.death_text({"second": 1021.4, "points": 6}) == "17:01, your death: 6 points of win chance"
    assert pr.kill_text({"second": 1595, "points": 4}) == "26:35, kill you shared in: 4 points"
    assert pr.team_text("dragon", {"net": -7, "gains": 1, "losses": 8}) == "Dragon: 1 point gained, 8 lost"
    assert pr.season_text({"kind": "Void Grubs", "loss": 3.2, "games": 104}) == "Void Grubs: 3 points lost per game, over 104 games"
