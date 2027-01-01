"""Checks on which deaths a player is asked to explain, with made-up games."""

from flexreview.own_deaths import code, costly, died, facts, outnumbered, story
from tests.test_practice import game

CHAMPS = ["Kayle", "Vi", "Ahri", "Jinx", "Lulu", "Darius", "Sejuani", "Zed", "Ashe", "Thresh"]


def with_deaths(*seconds: int, victim: int = 1, killer: int = 6, helpers: tuple = (7,)) -> dict:
    return {**game(1, 100), "kills": [[t, killer, victim, list(helpers), 3000.0, 12000.0] for t in seconds]}


def test_the_three_biggest_falls_in_the_order_they_happened():
    wc = [50.0] * 5 + [48, 40, 40, 20, 10, 30, 30, 26, 22, 22, 22, 22, 22, 22, 22, 21]
    got = costly(with_deaths(130, 310, 430, 700, 750), wc, 0, 0, CHAMPS)  # falls of 2, 8, 30, 8 and 4 points
    assert [(d["t"], d["before"], d["after"]) for d in got] == [(310, 48, 40), (430, 40, 10), (700, 30, 22)] and got[0]["at"] == "5:10"
    assert costly(with_deaths(130), [50.0] * 21, 0, 0, CHAMPS) == [] and costly(with_deaths(310), wc, 0, 1, CHAMPS) == []


def test_a_death_at_the_very_end_is_safe():
    assert costly(with_deaths(1259), [50.0] * 20 + [40.0], 0, 0, CHAMPS) == [] and costly(with_deaths(1199), [50.0] * 20 + [40.0], 0, 0, CHAMPS)[0]["after"] == 40


def test_the_story_only_says_what_is_in_the_data():
    g = with_deaths(300)
    k = g["kills"][0]
    assert story(g, k, 0, CHAMPS).startswith("The river by Baron. ") and "Killed by Darius with 1 helping." in story(g, k, 0, CHAMPS)
    assert "a tower or minions" in story(g, [300, 0, 1, [], None, None], 0, CHAMPS) and story(g, [300, 0, 1, [], None, None], 0, CHAMPS).startswith("Killed")


def test_a_game_keeps_its_code():
    assert code(1766400000000) == code(1766400000000.0) != code(1766400000001) and len(code(1)) == 10


def test_the_facts_an_answer_is_held_against():
    g = with_deaths(300)
    for p, (x, y) in zip(g["frames"][5], [(3000, 12000), (3500, 12000), (12000, 2000), (12000, 2000), (12000, 2000)] + [(3000, 12000)] * 5):
        p[0], p[1] = x, y
    f = facts(g, g["kills"][0], 0)
    assert f == {"half": "river", "hit": 2, "mates": 1} and not outnumbered(f)
    deep = [300, 6, 1, [7, 8], 12000.0, 12500.0]
    assert facts(g, deep, 0) == {"half": "theirs", "hit": 3, "mates": 0} and facts(g, [300, 1, 6, [], 12000.0, 12500.0], 5)["half"] == "ours"
    unknown = facts(g, [300, 0, 1, [], None, None], 0)
    assert unknown == {"half": None, "hit": 0, "mates": None} and not outnumbered(unknown)
    assert died({**g, "kills": [*g["kills"], deep]}, 0, 0) == {"n": 2, "theirs": 1, "crowd": 1} and died(g, 0, 2)["n"] == 0
