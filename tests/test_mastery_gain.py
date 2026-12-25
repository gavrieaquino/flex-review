"""Checks on how much a win and a loss add to mastery, with made-up games."""

from flexreview.research.mastery_gain import explain, measure


def match(end: float, champion: int = 7, win: bool = True) -> dict:
    return {"info": {"gameCreation": (end - 1800) * 1000, "gameDuration": 1800, "queueId": 440, "participants": [{"puuid": "me", "championId": champion, "win": win}]}}


def test_only_one_game_can_explain_a_rise():
    assert explain([match(5000)], "me", 7, 900, 4000, 6000) == {"gain": 900, "win": True, "queue": 440, "minutes": 30.0}
    assert explain([match(5000), match(5500)], "me", 7, 900, 4000, 6000) is None  # two games: no telling which gave what
    assert explain([match(5000, champion=8)], "me", 7, 900, 4000, 6000) is None and explain([match(9000)], "me", 7, 900, 4000, 6000) is None


def test_a_win_bonus_needs_enough_games_on_the_normal_map():
    rows = [{"gain": 900 + n, "win": True, "queue": 440} for n in range(20)] + [{"gain": 600 + n, "win": False, "queue": 420} for n in range(20)]
    m = measure(rows)
    assert m["wins"] == m["losses"] == 20 and 300 < m["gap_high"] < 310
    assert measure(rows[:30]) is None and measure([{**r, "queue": 450} for r in rows]) is None
