"""Checks on the one goal each with made-up games where the answer is known."""

from flexreview import goals as q
from tests.test_practice import game

PROS = {r: {"mean": {"cs15": 140, "deaths15": 0.7, "alone": 0.8, "setup": 25, "pinks": 5}, "sd": {"cs15": 15, "deaths15": 0.8, "alone": 0.9, "setup": 15, "pinks": 2}} for r in ("top", "jng", "mid", "bot", "sup")}
GOAL = {"name": "a", "goal": "cs15", "line": 105.0, "seat": 0, "before": [12, 30], "started": 100, "loop": None}


def past(n: int = 40) -> list[dict]:
    return [game(d, 90 + d % 10 * 3) for d in range(n)]  # 90, 93 ... 117


def test_the_line_is_the_one_reached_about_4_times_in_10():
    x = q.offer(past(), "a", PROS)
    assert [(g["goal"], g["line"], g["before"]) for g in x] == [("cs15", 110.0, [9, 30])]  # 105 was reached 15 times, just as far from 4 in 10, so the harder one
    assert q.line_for("deaths15", [0, 1, 2, 3, 4] * 6) == (1.0, 12) and q.line_for("deaths15", [3.0] * 30) is None
    assert q.offer(past(), "e", PROS) == [] and q.offer(past(10), "a", PROS) == [] and q.offer(past(), "nobody", PROS) == []  # a support, too few games, no games


def test_the_harder_line_wins_a_tie():
    assert q.line_for("pinks", [3.0] * 10 + [2.0] * 4 + [0.0] * 16) == (3.0, 10)  # 10 and 14 of 30 are as far from 4 in 10


def test_a_game_counts_only_after_the_start_and_in_the_role():
    games = [game(99, 200), game(101, 110), game(102, 104), game(103, 200, names="bacde"), game(104, 200, subs=("a",)), game(105, 105)]
    f = q.follow(GOAL, games)
    assert [(x["id"], x["hit"]) for x in f["done"]] == [(2, True), (3, False), (6, True)] and f["done"][0]["text"] == "110 CS by minute 15" and f["verdict"] is None


def test_it_waits_for_the_team_practice():
    goal = {**GOAL, "loop": {"habit": "cs15", "started": 90, "practice_games": 3}}
    games = [game(d, 110) for d in (95, 101, 102, 103, 104)]
    assert (q.follow(goal, games[:2])["waiting"], q.follow(goal, games[:2])["done"]) == (1, [])
    assert [x["id"] for x in q.follow(goal, games)["done"]] == [4, 5] and q.follow(goal, games)["waiting"] == 0


def test_the_verdict_comes_after_ten_and_says_when_it_could_be_luck():
    def run(hits: int, n: int = 10) -> str | None:
        return q.follow(GOAL, [game(101 + i, 110 if i < hits else 100) for i in range(n)])["verdict"]

    assert run(9, 9) is None and run(9) == "Clearly more often than before. Time to raise it."
    assert run(8) == "The change could be luck. Time to raise it." and "Keep going" in run(4) and "easier" in run(3)
    assert run(9, 14) == run(9) and abs(q.chance(10, 10, [0, 30]) - 1 / 847660528) < 1e-12


def test_a_new_goal_keeps_the_old_results():
    new = {**GOAL, "line": 110.0, "started": 150}
    a, b = q.by_player([GOAL, new], [game(d, 107) for d in (120, 140, 160)])["a"]
    assert [x["hit"] for x in a["done"]] == [True, True] and [x["hit"] for x in b["done"]] == [False]
    assert q.replaced([GOAL], new, unplayed=True) == [new] and q.replaced([GOAL], new, unplayed=False) == [GOAL, new] and q.replaced([{**GOAL, "name": "b"}], new, unplayed=True)[0]["name"] == "b"


def test_goals_of_different_kinds_run_side_by_side():
    other = {**GOAL, "goal": "deaths15", "line": 1.0, "started": 130}
    games = [game(d, 107) for d in (120, 140, 160)]
    a, b = q.by_player([GOAL, other], games)["a"]
    assert (a["key"], a["now"], len(a["done"]), b["key"], b["now"], len(b["done"])) == ("cs15", True, 3, "deaths15", True, 2)
    a, b, c = q.by_player([{**GOAL, "stopped": 150}, other, {**other, "started": 150}], games)["a"]
    assert (a["now"], len(a["done"]), b["now"], len(b["done"]), c["now"], len(c["done"])) == (False, 2, False, 1, True, 1)
    assert q.replaced([GOAL, other], {**GOAL, "started": 170}, unplayed=True)[0] is other


def test_a_fourth_goal_is_refused_and_so_is_restarting_one_halfway():
    now = [{"key": k, "title": k, "done": [], "verdict": None} for k in ("cs15", "deaths15", "pinks")]
    assert "Stop one first" in q.refusal(now, "alone") and q.refusal(now, "cs15") is None and q.refusal(now[:2], "alone") is None
    assert "still running" in q.refusal([{**now[0], "done": [1]}], "cs15") and q.refusal([{**now[0], "done": [1]}], "pinks") is None and q.refusal([{**now[0], "done": [1], "verdict": "x"}], "cs15") is None


def test_words():
    assert q.words("deaths15", 1) == "At most 1 death before minute 15" and q.words("deaths15", 0, True) == "no deaths before minute 15" and q.words("alone", 2, True) == "caught alone 2 times" and q.words("pinks", 0, True) == "bought 0 control wards"
