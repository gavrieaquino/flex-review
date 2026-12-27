"""Checks on what a player does well, with made-up numbers where the answer is known."""

import numpy as np

from flexreview.players import JUDGED
from flexreview.strengths import ahead, differs, strengths
from flexreview.team_summary import pattern

PRO = {"mean": dict.fromkeys(JUDGED, 10.0), "sd": dict.fromkeys(JUDGED, 2.0)}
WORSE = {k: 14.0 if k in ("deaths", "deaths15", "alone") else 6.0 for k in JUDGED}  # two standard deviations short on everything


def run(late: dict | None = None, n: int = 40, **level: float) -> dict:
    rng = np.random.default_rng(3)
    past = [("a", 0, {k: v + rng.normal(0, 0.3) for k, v in {**WORSE, **level, **(late or {} if i >= n - 10 else {})}.items()}, {}) for i in range(n)]
    p = pattern(past, "a", {"top": PRO})
    return {**strengths(past, p, PRO, 0), "work": p["work"] if p else None}


def test_pro_level_comes_first_and_at_most_three():
    got = run(share=14, vision=12, cs15=11, setup=10.5)
    assert [w["title"] for w in got["well"]] == ["Joins the fights", "Wards well", "Farms well early"] and got["form"] is None
    assert got["well"][0] == {"title": "Joins the fights", "note": "In on our kills", "you": "14%", "them": "pros 10%", "closest": False}


def test_closest_is_only_for_when_there_is_nothing_else():
    one = run(share=14, vision=9)["well"]
    assert [w["title"] for w in one] == ["Joins the fights"] and run(vision=9)["well"][0]["closest"] and run(vision=9)["well"][0]["you"] == "9.0"
    short = run()
    assert [w["title"] for w in short["well"]] == ["Closest to pros"] and len(short["work"]) == 2


def test_nothing_is_both_a_strength_and_something_to_work_on():
    got = run(late={"cs15": 5.0}, cs15=2.0)  # better lately, and still what is furthest from pros
    assert got["work"][0][0] == "cs15" and [x["label"] for x in got["form"]["better"]] == ["CS at 15"] and not any("CS by minute 15" in w["note"] for w in got["well"])


def test_a_goal_is_not_also_a_strength():
    past = [("a", 0, {**WORSE, "share": 14 + i % 3, "vision": 12 + i % 3}, {}) for i in range(40)]
    p = pattern(past, "a", {"top": PRO})
    assert [w["title"] for w in strengths(past, p, PRO, 0, ("share",))["well"]] == ["Wards well"]


def test_early_deaths_and_deaths_count_once():
    assert [w["title"] for w in run(deaths=8, deaths15=6)["well"]] == ["Stays alive early"]


def test_ahead_of_the_same_role_is_counted_game_by_game():
    rng = np.random.default_rng(2)
    past = []
    for _ in range(40):
        pace = rng.normal(0, 3)  # a game both do well in says nothing about who is better
        past.append(("a", 0, {**WORSE, "vision": 8 + pace + rng.normal(0, 0.5)}, {**WORSE, "vision": 7 + pace}))
    assert list(ahead(past, "a", 0, "top")) == ["vision"] and ahead(past[:14], "a", 0, "top") == {} and ahead([(n, r, b, a) for n, r, a, b in past], "a", 0, "top") == {}
    p = pattern(past, "a", {"top": PRO})
    well = strengths(past, p, PRO, 0)["well"]
    assert ("vision" in {k for k, _ in p["work"]}) or (well[0]["title"] == "Wards well" and well[0]["them"].startswith("opponents"))


def test_form_knows_which_way_is_better():
    got = run(late={"alone": 12.5, "share": 5.0}, share=7.0)
    assert got["form"] == {"better": [{"label": "Times caught alone", "now": got["form"]["better"][0]["now"], "before": got["form"]["better"][0]["before"]}], "worse": got["form"]["worse"]}
    assert [x["label"] for x in got["form"]["worse"]] == ["In on kills"] and any(w["title"] == "Getting better" and w["note"].startswith("Times caught alone") for w in got["well"])


def test_form_is_rarely_wrong_when_nothing_changed():
    rng = np.random.default_rng(5)
    wrong = np.mean([any(differs(x[:30], x[30:], 8) for x in rng.normal(size=(8, 40))) for _ in range(1500)])
    assert 0.02 < wrong < 0.075 and differs([1.0] * 30, [1.0] * 10, 8) == 0


def test_too_few_games():
    assert run(n=7) == {"well": [], "form": None, "work": None} and run(n=24, late={"share": 20})["form"] is None
