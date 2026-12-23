"""Checks on made-up games where the right answer is known. No real match data is needed."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game_report import moments, page, scorecard
from measure import MEASURES, alone, measure, state, swap_minute, win_chance
from pull_stack import POSITIONS, keep, player_order
from stack_report import habits, report
from timeline import compact, zone

SPOT = {"top": (1200, 12000), "jng": (5000, 8500), "mid": (7400, 7400), "bot": (12800, 1500), "dragon": (9800, 4400)}


def frame(minute: int, blue_gold: int = 0, swap: bool = False, dragon: int = 0) -> list:
    """Ten players in lane. `swap` trades blue's mid and bot; `dragon` sends that many blue players to the pit."""
    order = ["top", "jng", "bot", "mid", "mid"] if swap else ["top", "jng", "mid", "bot", "bot"]
    blue = [SPOT["dragon"] if i < dragon else SPOT[z] for i, z in enumerate(order)]
    red = [SPOT[z] for z in ("top", "jng", "mid", "bot", "bot")]
    return [[*p, 500 + 300 * minute + (blue_gold if i < 5 else 0), 0, 0] for i, p in enumerate(blue + red)]


def game(win: bool = True, blue_gold: int = 100) -> dict:
    return {"frames": [frame(m, blue_gold, swap=m >= 14, dragon=4 if m == 20 else 0) for m in range(31)],
            "kills": [[300, 6, 1, [], 0, 0], [600, 6, 2, [], 0, 0], [700, 1, 6, [], 0, 0], [1210, 1, 7, [], 0, 0]],
            "towers": [[800, 100, "BOT_LANE", "OUTER_TURRET"], [900, 200, "MID_LANE", "OUTER_TURRET"]],
            "monsters": [[1250, 100, "DRAGON"], [1500, 200, "BARON_NASHOR"]],
            "info": {"blue": True, "win": win, "date": 1766400000000}}


def test_zones():
    assert [zone(*SPOT[z]) for z in ("top", "mid", "bot", "jng")] == ["top", "mid", "bot", "jungle"]
    assert zone(500, 500) == zone(14300, 14300) == "base"
    assert zone(None, None) == "none"


def test_both_sides_mirror():
    b, r = measure(game(), True), measure(game(), False)
    assert (b["gold15"], r["gold15"]) == (500, -500)
    assert (b["deaths15"], r["deaths15"], b["our_deaths15"]) == (1, -1, 2)
    assert b["firsttower"] and not r["firsttower"] and not b["firstmidtower"] and r["firstbaron"]
    assert b["firstherald"] is None


def test_swap_is_found_only_for_the_team_that_swapped():
    assert (measure(game(), True)["swap"], measure(game(), True)["their_swap"]) == (14, None)
    one_visit = [frame(m, swap=m == 10) for m in range(20)]
    assert swap_minute(one_visit, 0) is None


def test_objective_setup_uses_the_snapshot_before_the_fight():
    d = measure(game(), True)["objectives"][0]
    assert (d["ours"], d["near_us"], d["near_them"], d["lost_us"], d["lost_them"]) == (True, 4, 0, 0, 1)


def riot_match(duration: int = 1800, broken_role: bool = False) -> dict:
    parts = [{"participantId": i + 1, "teamId": 100 if i < 5 else 200, "puuid": f"p{i}", "win": i >= 5, "championName": "X",
              "teamPosition": POSITIONS[4 - i % 5]} for i in range(10)]  # listed support first
    if broken_role:
        parts[0]["teamPosition"] = ""
    return {"info": {"participants": parts, "gameDuration": duration, "gameCreation": 0}}


def test_players_are_reordered_by_role():
    order = player_order(riot_match()["info"]["participants"])
    assert (order[1], order[5], order[6], order[10]) == (5, 1, 10, 6)


@pytest.mark.parametrize(("match", "need"), [(riot_match(duration=300), 5), (riot_match(broken_role=True), 5), (riot_match(), 6)])
def test_unusable_games_are_dropped(match, need):
    assert keep(match, {f"p{i}" for i in range(5, 10)}, need) is None


def test_keeps_the_stack_side():
    k = keep(riot_match(), {f"p{i}" for i in range(5, 10)}, 5)
    assert (k["blue"], k["win"]) == (False, True)


def test_compact_reads_riot_format():
    pf = {str(i): {"participantId": i, "position": {"x": i, "y": i}, "totalGold": i, "xp": 0, "minionsKilled": 1,
                   "jungleMinionsKilled": 2} for i in range(1, 11)}
    ev = [{"type": "CHAMPION_KILL", "timestamp": 61000, "killerId": 0, "victimId": 1},
          {"type": "BUILDING_KILL", "timestamp": 1, "teamId": 200, "buildingType": "TOWER_BUILDING", "laneType": "MID_LANE"},
          {"type": "ELITE_MONSTER_KILL", "timestamp": 885000, "killerId": 0, "killerTeamId": 300, "monsterType": "HORDE"}]
    c = compact({"info": {"frames": [{"participantFrames": pf, "events": ev}]}}, {i: 11 - i for i in range(1, 11)})
    assert c["frames"][0][9] == [1, 1, 1, 0, 3]
    assert c["kills"][0][1:3] == [0, 10] and c["towers"][0][1] == 100
    assert c["monsters"] == []  # despawned, not taken


PRO = {"levers": {k: {"label": k, "check": {"win": 65}} for k in ("deaths15", "grubs", "firstdragon", "firstherald", "firsttower",
                                                                 "firstmidtower", "firsttothreetowers", "firstbaron")},
       "roles": {"check": {r: {"win": 57} for r in ("top", "jng", "mid", "bot", "sup")}},
       "leads": {"golddiffat15": [{"from": 0, "to": 1000, "held": 56.0}, {"from": 1000, "to": 99999, "held": 80.0}]}}
MAP = {"swap": {"swapped": 80.0, "minute_quartiles": [0, 0, 15, 0, 0]},
       "objectives": {k: {"lost_a_player_just_before": {"took": 30}} for k in ("DRAGON", "BARON_NASHOR")}}


def test_habits_point_the_right_way():
    h = {x["name"]: x for x in habits([measure(game(), True)] * 12, PRO)}
    assert h["Deaths before 15 minutes"]["clear"] and h["firstbaron"]["clear"]
    assert h["Top gold at 15 minutes"]["good"] and h["firsttower"]["good"]
    assert "firstherald" not in h  # nobody took it


def test_report_reads_end_to_end():
    text = report([game(win=i % 3 == 0) for i in range(12)], PRO, MAP)
    assert "4 wins, 8 losses" in text and "12 of 12 games" in text and "nan" not in text


MODEL = [0.1, 0.1, 0.05, 0.05, 0.1, 0.1, 0.5]
TYPICAL = {k: {"winners": 1.0 if up else 0.0, "losers": -1.0 if up else 1.0} for k, (_, up) in MEASURES.items()}
FULL_MAP = {"swap": {"minute_quartiles": [13, 14, 15, 16, 19]}, "objectives": {
    k: {"players_ahead_near_pit": {str(i): {"took": 50 + 10 * i} for i in range(4)}} for k in ("DRAGON", "BARON_NASHOR")}}


def test_state_and_win_chance_mirror():
    g = game()
    assert state(g, 26, True) == [-v for v in state(g, 26, False)]
    assert all(abs(a + b - 100) < 1e-9 for a, b in zip(win_chance(g, True, MODEL), win_chance(g, False, MODEL)))


def test_alone_needs_two_enemies_and_no_friend_near():
    g = game()
    far, home = (12800, 13000), SPOT["bot"]
    assert alone(g, [600, 6, 1, [7], *far], 0)
    assert not alone(g, [600, 6, 1, [], *far], 0)  # one on one
    assert not alone(g, [600, 6, 4, [7], *home], 0)  # support is there


def test_moments_never_overlap_and_ignore_small_moves():
    mo = moments({}, [50, 50, 50, 60, 70, 69.5, 66, 60, 61.5, 50])
    assert [(m["from"], m["to"], round(m["move"])) for m in mo] == [(2, 4, 20), (5, 7, -10), (8, 9, -12)]


def test_scorecard_uses_pro_medians():
    rows = {r["label"]: r["verdict"] for r in scorecard({"gold15_top": 1, "gold15_mid": -1, "gold15_bot": 0, "our_deaths15": 1, "alone10": 0.0}, TYPICAL)}
    assert sorted(rows.values()) == ["between", "right", "right", "wrong", "wrong"]


@pytest.mark.parametrize("blue", [True, False])
def test_page_holds_together(blue):
    info = {"blue": blue, "win": blue, "champs": [f"C{i}" for i in range(1, 11)], "names": ["<b>x</b>"] * 5, "minutes": 30.0, "against": "",
            "when": "today", "title": "t"}
    text = page(game(), info, {"model": MODEL, "typical": TYPICAL, "games": 1}, FULL_MAP)
    assert "<b>x</b>" not in text and "nan" not in text and "Replay from" in text
