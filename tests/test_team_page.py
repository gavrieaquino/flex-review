"""Checks on the team page with made-up games. No real match data and no network."""

import copy
import datetime as dt
import json

import pytest

from flexreview import team_page
from flexreview.game_report import prepare
from flexreview.team_page import SLOT, collect, page
from tests.test_review import FULL_MAP, MODEL, PRO, PROS, TYPICAL, NoArt
from tests.test_review import game as made_up

BENCH = {"model": MODEL, "typical": TYPICAL, "games": 1, "players": PROS}
SUB, EVIL = "Quillfeather", "</script><b>"
NAMES = ["Ann", EVIL, "Cat", "Dan", SUB]
DAY = 86_400_000


class Faces(NoArt):
    def name(self, c):
        return f"The {c}"

    def face(self, c):
        return f"data:{c}"

    def map(self):
        return "data:map"


def game(n: int, cs: float = 100, blue: bool = True) -> dict:
    g = made_up(win=n % 2 == 0)
    for f in g["frames"]:
        for p in f:
            p[4] = cs
    stats = [{"cs": 200, "vision": 20 + n, "pinks": 2, "damage": 9000}] * 10
    g["info"] = {"blue": blue, "win": n % 2 == 0, "date": 1766400000000 + n * DAY, "names": NAMES, "roster": [x != SUB for x in NAMES], "minutes": 30.4,
                 "champs": [f"C{i}" for i in range(10)], "stats": stats}
    return g


def data(games: list[dict], practice: dict | None = None) -> dict:
    return collect(copy.deepcopy(games), BENCH, FULL_MAP, PRO, Faces(), practice, dt.datetime(2026, 12, 24, 3, 20))


LOOP = {"name": "CS at 15 minutes", "now": 102.21, "target": 107.92, "level": None, "played": 0, "practice_games": 20, "verdict": None, "tip": "Farm.", "format": "{:.0f}"}


def test_the_shape_is_the_one_in_the_plan():
    d = data([game(n, blue=n % 3 > 0) for n in range(9)], LOOP)
    assert set(d) == {"made", "record", "practice", "map", "faces", "players", "games"}
    assert d["made"] == "24 December 2026, 03:20" and d["record"] == {"games": 9, "wins": 5, "losses": 4, "last": [5, 9]}
    assert set(d["practice"]) == {"name", "sentence", "start", "target", "level", "played", "of", "verdict", "tip"} and d["practice"]["start"] == 102
    assert {frozenset(p) for p in d["players"]} == {frozenset(("name", "role", "games", "champ", "stats", "work"))}
    assert set(d["players"][0]["stats"][0]) == {"label", "you", "pro", "shade", "far"} and set(d["players"][0]["work"][0]) == {"text", "tip"}
    for g in d["games"]:
        assert set(g) == {"id", "win", "when", "minutes", "headline", "score", "team", "against", "chance", "swings", "first", "players", "habits", "firsts", "swap"}
        assert [set(t) for t in g["team"]] == [{"name", "role", "champ", "mine"}] * 5 and len(g["against"]) == 5
        assert not {t["champ"] for t in g["team"]} & set(g["against"]) and all(0 <= v <= 100 for v in g["chance"])
        for x in g["swings"]:
            assert set(x) == {"at", "good", "title", "story", "pro", "before", "after", "from", "to", "map"} and set(x["map"]) == {"people", "deaths"}
            assert all(set(p) == {"champ", "us", "x", "y"} and 0 <= p["x"] <= 100 and 0 <= p["y"] <= 100 for p in x["map"]["people"])
            assert sum(p["us"] for p in x["map"]["people"]) == 5 and all(set(k) == {"us", "x", "y"} for k in x["map"]["deaths"])
        for p in g["players"]:
            assert set(p) == {"name", "role", "champ", "kda", "gold15", "good", "work", "stats"} and all(set(w) == {"title", "text", "tip"} for w in p["work"])
            assert all(set(s) == {"label", "you", "pro", "usual", "shade", "far", "at", "usual_at"} for s in p["stats"])
        assert all(set(h) == {"label", "us", "them", "typical", "shade"} for h in g["habits"]) and all(set(f) == {"label", "us", "pro"} for f in g["firsts"])
    assert any(g["swings"] for g in d["games"]) and data([game(0)])["practice"] is None


def test_faces_use_the_names_in_the_games():
    d = data([game(n) for n in range(2)])
    assert set(d["faces"]) == {c for g in d["games"] for c in (*g["against"], *(t["champ"] for t in g["team"]))}
    assert d["players"][0]["champ"] in d["faces"]


def test_a_sub_is_never_named():
    d = data([game(n) for n in range(9)])
    assert SUB not in page(d, SLOT) and SUB not in str(d)
    assert [t["name"] for t in d["games"][0]["team"] if not t["mine"]] == ["Sub"] and d["games"][0]["players"][4]["name"] == "Sub"
    assert len(d["players"]) == 4 and "Sub" not in [p["name"] for p in d["players"]]


def test_a_name_cannot_break_out_of_the_script():
    d = data([game(0)])
    d["games"][0]["team"][0]["name"] = "a\u2028b\u2029c<!--<script>" + SLOT
    text = page(d, f"<script>const D = {SLOT};</script>")
    assert text.count("</script>") == 1 and text.count("<") == 2 and "\u2028" not in text and "\u2029" not in text
    assert json.loads(text.removeprefix("<script>const D = ").removesuffix(";</script>")) == d
    with pytest.raises(ValueError):
        page(d, "<script></script>")


def test_newest_game_comes_first_whatever_the_file_order():
    got = data([game(n) for n in (3, 0, 4, 1)])["games"]
    assert [g["id"] for g in got] == [4, 3, 2, 1]
    assert [g["win"] for g in got] == [True, False, False, True]


def test_later_games_do_not_change_an_earlier_one():
    old = [game(n, cs=100 + n) for n in range(7)]
    before, after = data(old), data([*old, *(game(n, cs=200) for n in range(7, 12))])
    assert before["games"] == after["games"][5:]
    usual = [g["players"][0]["stats"][0]["usual"] for g in before["games"]]
    assert usual == ["102", "102", "", "", "", "", ""]  # shown from the sixth game, and never counting the game itself


def test_values_match_the_pdf():
    games = [game(n, cs=100 + n) for n in range(7)]
    past = [row for g in games[:-1] for row in team_page.game_rows(g)]
    d = prepare(games[-1], {**games[-1]["info"], "when": "x"}, BENCH, FULL_MAP, Faces(), past)
    got = data(games)["games"][0]
    for mine, theirs in zip(got["players"], d["players"], strict=True):
        assert [(s["label"], s["you"], s["pro"], s["usual"], s["shade"], s["far"]) for s in mine["stats"]] == [(t["label"], t["you"], t["pro"], t["usual"], t["shade"], t["far"]) for t in theirs["table"]]
        assert mine["good"] == theirs["good"] and [(w["title"], w["text"], w["tip"]) for w in mine["work"]] == theirs["work"]
    assert [(x["title"], x["before"], x["after"]) for x in got["swings"]] == [(x["title"], round(x["before"]), round(x["after"])) for x in d["swings"]]
    assert got["chance"] == [round(v, 1) for v in d["wc"]]


def test_a_missing_template_is_said_plainly(monkeypatch, tmp_path):
    monkeypatch.setattr(team_page, "__file__", str(tmp_path / "team_page.py"))
    with pytest.raises(SystemExit, match="template is missing"):
        team_page.main()


def test_a_pdf_of_an_older_game_ignores_later_ones(tmp_path, monkeypatch):
    from flexreview import players

    dates = {"A_1": 10, "A_2": 20, "A_3": 30}
    for gid in dates:
        (tmp_path / f"{gid}.json.gz").touch()
    monkeypatch.setattr(players, "read", lambda f: {"info": {"date": dates[f.name.split(".")[0]]}})
    monkeypatch.setattr(players, "game_rows", lambda g: [g["info"]["date"]])
    assert players.history(tmp_path, "A_2") == [10] and players.history(tmp_path) == [10, 20, 30]
