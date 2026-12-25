"""Checks on the pairs of plays a person judges, with made-up prices."""

import random

import pytest

from flexreview.research import coach_quiz as q


def play(price: float, sec: float = 600) -> dict:
    return {"second": sec, "text": "Ahri died", "state": "kills 1 to 2, gold even", "dead": "0 of us and 0 of them already dead", "price": price}


def test_pairs_have_an_answer_and_use_no_play_twice():
    found = [play(p, s) for s, p in enumerate([1, 1.5, 3, 4, 6, 9, 9.5, 12])]
    ps = q.pairs(found, 3, random.Random(1))
    used = [x["second"] for p in ps for x in p]
    assert len(ps) == 3 and len(set(used)) == 6 and all(abs(a["price"] - b["price"]) >= 2 for a, b in ps)
    assert q.pairs([play(1), play(1.5)], 3, random.Random(1)) == []


def test_the_page_never_shows_a_price():
    text = q.page([("Win, 30 min", [[play(7.654321), play(3.210987)]])])
    assert "7.65" not in text and "3.21" not in text and "10:00, Ahri died" in text


def test_only_kinds_judged_on_both_sides_are_priced():
    result = {"network": {"C": {"dragon": {"pass": True, "off": [1, 2]}, "Elder Dragon": {"pass": True, "off": [1]}, "Baron": {"pass": False, "off": [1, 9]}}}}
    assert q.priced(result) == {"dragon"}


def test_score_leaves_out_what_was_not_answered():
    key = [{"A": 5, "B": 2, "more": "A"}, {"A": 1, "B": 4, "more": "B"}, {"A": 1, "B": 9, "more": "B"}]
    assert q.score("AAS", key).startswith("Agreed on 1 of 2, 1 not answered.")
    with pytest.raises(SystemExit):
        q.score("AB", key)
