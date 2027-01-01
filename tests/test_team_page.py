"""Checks on the team page with made-up games. No real match data and no network."""

import copy
import datetime as dt
import json
from pathlib import Path

import pytest

from flexreview import team_page
from flexreview.game_report import prepare
from flexreview.team_page import SLOT, cards, collect, page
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


LOOP = {"habit": "cs15", "name": "CS at 15 minutes", "now": 102.21, "target": 107.92, "level": None, "played": 0, "practice_games": 20, "verdict": None, "tip": "Farm.", "format": "{:.0f}"}


def test_the_shape_is_the_one_in_the_plan():
    d = data([game(n, blue=n % 3 > 0) for n in range(9)], LOOP)
    assert set(d) == {"made", "record", "practice", "map", "faces", "players", "mastery", "games", "draft_note", "art", "splash", "hero", "room", "pro", "patterns", "streak", "tilt", "farm", "wards"}
    assert d["made"] == "24 December 2026, 03:20" and d["record"] == {"games": 9, "wins": 5, "losses": 4, "last": [5, 9]}
    assert set(d["practice"]) == {"name", "sentence", "start", "target", "level", "played", "of", "verdict", "tip"} and d["practice"]["start"] == 102
    assert {frozenset(p) for p in d["players"]} == {frozenset(("name", "role", "games", "champ", "stats", "work", "champions", "twin", "goals", "well", "form"))}
    assert set(d["players"][0]["stats"][0]) == {"label", "you", "pro", "shade", "far"} and set(d["players"][0]["work"][0]) == {"text", "tip"}
    for g in d["games"]:
        assert set(g) == {"id", "code", "win", "when", "minutes", "headline", "score", "team", "against", "chance", "swings", "first", "players", "habits", "firsts", "swap", "draft", "replay"}
        assert [set(t) for t in g["team"]] == [{"name", "role", "champ", "mine"}] * 5 and len(g["against"]) == 5
        assert not {t["champ"] for t in g["team"]} & set(g["against"]) and all(0 <= v <= 100 for v in g["chance"])
        for x in g["swings"]:
            assert set(x) == {"at", "good", "title", "story", "pro", "before", "after", "start", "from", "to"}
        for p in g["players"]:
            assert set(p) == {"name", "role", "champ", "kda", "gold15", "good", "work", "stats", "farm", "tilt", "why", "died"} and all(set(w) == {"title", "text", "tip"} for w in p["work"])
            assert all(set(s) == {"label", "you", "pro", "usual", "shade", "far", "at", "usual_at"} for s in p["stats"])
        assert all(set(h) == {"label", "us", "them", "typical", "shade"} for h in g["habits"]) and all(set(f) == {"label", "us", "pro"} for f in g["firsts"])
    assert any(g["swings"] for g in d["games"]) and data([game(0)])["practice"] is None


def test_large_cards_are_each_players_five_most_played():
    champs = [{"champ": c, "games": n} for c, n in (("A", 1), ("B", 3), ("C", 4), ("D", 5), ("E", 6), ("F", 7), ("A", 3))]  # A in two roles: 4 games
    assert cards([{"champ": "Z", "champions": champs}]) == {"Z", "A", "C", "D", "E", "F"}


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


INFO = {f"c{i}": {"tank": i == 0, "control": 2} for i in range(10)}
FACTS = {"info": INFO, "seat": {f"c{i}": {str(i % 5): 100} for i in range(10)}, "dealt": {f"c{i}": [100, 0, 0] for i in range(10)}, "mix": 0.9, "soft": 3}
RESULT = {"points": 2.04, "low": -1.0, "high": 5.1, "games": 130}


def put(path, what):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(what if isinstance(what, str) else json.dumps(what), encoding="utf-8")


def found(root, checks=None, matchups=None, facts=FACTS) -> dict:
    """What `optional` makes of a folder with these files in it."""
    put(root / "data" / "mastery" / "1766400000.json", {"Ann#OLD": {"1": 1}})
    put(root / "data" / "mastery" / "1766500000.json", {"Ann#SECRET": {"1": 5000, "999": 7}, "Cat#A": {"2": 1}, "Cat#B": {"2": 2}})
    if checks:
        put(root / "reports" / "results" / "draft_checks.json", {"checks": {k: {"pass": v} for k, v in checks.items()}})
        put(root / "data" / "draft" / "facts.json", facts)
    if matchups:
        put(root / "data" / "draft" / "matchups.json", matchups)
    return team_page.optional(root, {str(i + 1): f"c{i}" for i in range(10)})


def with_tests(games, tests) -> dict:
    return collect(copy.deepcopy(games), BENCH, FULL_MAP, PRO, Faces(), None, dt.datetime(2026, 12, 24, 3, 20), tests)


def test_without_the_optional_files_there_are_no_test_numbers(tmp_path):
    d = with_tests([game(0), game(1)], team_page.optional(tmp_path, {}))
    assert d == data([game(0), game(1)]) and d["mastery"] is None
    for g in d["games"]:
        assert g["draft"]["checks"] == [] and g["draft"]["matchups"] is None and [o["mastery"] for o in g["draft"]["ours"]] == [None] * 5
    assert all(c["mastery"] is c["overall"] is c["cost"] is None for p in d["players"] for c in p["champions"])


def test_champion_records_count_only_the_right_player():
    games = [game(n) for n in range(5)]
    games[1]["info"]["champs"] = [f"C{i}" for i in (1, 0, 2, 3, 4, 5, 6, 7, 8, 9)]  # Ann and the jungler swap champions
    games[2]["info"]["roster"] = [False, True, True, True, False]  # a sub with Ann's name
    games[3]["info"]["blue"] = False
    ann = next(p for p in data(games)["players"] if p["name"] == "Ann")["champions"]
    assert [(c["champ"], c["role"], c["games"], c["wins"], c["losses"]) for c in ann] == [("The C0", "top", 2, 2, 0), ("The C5", "top", 1, 0, 1), ("The C1", "top", 1, 0, 1)]


def test_earlier_games_count_only_the_ones_before(tmp_path):
    games = [game(n) for n in range(3)]
    games[2]["draft"] = {"asked": 1, "players": [[i, 1000 + i, 30] for i in range(10)]}
    ours = [g["draft"]["ours"] for g in data(games)["games"]]
    assert [[o["earlier"] for o in x] for x in ours] == [[2, 2, 2, 2, None], [1, 1, 1, 1, None], [0, 0, 0, 0, None]]
    assert [o["mastery"] for o in ours[0]] == [1000, 1001, 1002, 1003, 1004] and ours[1][0]["mastery"] is None
    games[2]["info"]["blue"] = False
    text = json.dumps(data(games)["games"][0]["draft"])
    assert "1005" in text and "1000" not in text  # never the opponents' points


def test_mastery_comes_from_the_newest_save_and_shows_no_ids(tmp_path):
    d = with_tests([game(0)], found(tmp_path))
    points = {p["name"]: p["champions"][0]["mastery"] for p in d["players"]}
    assert points["Ann"] == 5000 and points["Cat"] is None and d["mastery"] == team_page.day(dt.datetime.fromtimestamp(1766500000))
    text = page(d, SLOT)
    assert "#" not in text and "SECRET" not in text and SUB not in text


def test_a_failed_check_never_appears(tmp_path):
    g = with_tests([game(0)], found(tmp_path, {"role": True, "damage mix": True, "front line": False, "crowd control": False, "lane matchup": True}))["games"][0]
    assert [(c["label"], c["good"]) for c in g["draft"]["checks"]] == [("Role", True), ("Damage mix", False)] and g["draft"]["matchups"] is None
    assert with_tests([game(0)], found(tmp_path, {"role": False}))["games"][0]["draft"]["checks"] == []


def test_a_champion_the_facts_do_not_know_is_not_judged(tmp_path):
    facts = {**FACTS, "info": {k: v for k, v in INFO.items() if k != "c3"}, "seat": {**FACTS["seat"], "c2": {"2": 10}}}
    got = with_tests([game(0)], found(tmp_path, dict.fromkeys(("role", "damage mix", "front line", "crowd control"), True), facts=facts))
    assert [c["label"] for c in got["games"][0]["draft"]["checks"]] == ["Damage mix"]


@pytest.mark.parametrize(("strength", "matchups"), [(True, True), (True, False), (False, True), (False, False)])
def test_matchup_numbers_need_their_own_test_to_pass(tmp_path, strength, matchups):
    file = {"pass_strength": strength, "pass_matchups": matchups, "pairs": {"0|c0|c5": {**RESULT, "id": "SECRET"}, "1|c6|c1": RESULT}, "blind": {"0|c0": {**RESULT, "cost": 3.26}}}
    d = with_tests([game(0)], found(tmp_path, matchups=file))
    shown = {**RESULT, "points": 2.0}
    assert d["games"][0]["draft"]["matchups"] == ([shown, None, None, None, None] if matchups else None)
    top = next(p for p in d["players"] if p["name"] == "Ann")["champions"][0]
    assert top["overall"] == (shown if strength else None) and top["cost"] == (3.3 if matchups else None)
    assert "SECRET" not in str(d) and all(c["overall"] is c["cost"] is None for p in d["players"] if p["name"] != "Ann" for c in p["champions"])


def test_a_half_written_file_counts_as_missing(tmp_path):
    put(tmp_path / "data" / "draft" / "matchups.json", '{"pass_strength": true, "pa')
    assert "pairs" not in team_page.optional(tmp_path, {}) and not team_page.optional(tmp_path, {})["show_overall"]


def test_the_fonts_are_inside_the_page():
    css = team_page.fonts()
    assert css.count("@font-face") == 3 and "font-family: 'Anton'; font-weight: 400" in css and "http" not in css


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


def test_a_failed_matchup_test_is_called_failed(tmp_path):
    assert "note" not in team_page.optional(tmp_path, {})
    (tmp_path / "data" / "draft").mkdir(parents=True)
    (tmp_path / "data" / "draft" / "matchups.json").write_text('{"pass_strength": true, "pass_matchups": false, "pairs": {}, "blind": {}}', encoding="utf-8")
    got = team_page.optional(tmp_path, {})
    assert "left out" in got["note"] and "pairs" not in got


ROOM = {"champs": {f"c{i}": {"power": 0.1 * i, "games": 100, "seats": [i % 5], "picked": [0.1] * 5, "dealt": [100, 0], "tank": i == 0} for i in range(10)}, "side": -0.2, "usual": [0.0] * 5, "mix": 0.9,
        "checks": {"role": {"weight": -0.1, "often": 0.2}}, "games": 100, "until": 1766400000000, "show": True}


@pytest.mark.parametrize("show", [True, False])
def test_the_draft_room_needs_a_passed_percentage(tmp_path, show):
    put(tmp_path / "data" / "draft" / "room.json", {**ROOM, "show": show})
    tests = found(tmp_path)
    tests["mastery"]["Ann"]["c3"] = 25000
    d = with_tests([game(0), game(1)], tests)
    if not show:
        assert d["room"] is None
        return
    ann = next(p for p in d["room"]["roster"] if p["name"] == "Ann")
    assert ann["pool"] == {"c3": 25000}  # her 5,000 points on another champion are too few
    assert ann["low"] and all(0 < n < 10000 for n in ann["low"].values()) and d["room"]["mastery"] is None  # low points still count in the win chance, once mastery is in it
    mine = next(p for p in d["players"] if p["name"] == "Ann")
    assert ann["record"] and sum(ann["roles"]) == mine["games"] == 2
    assert sum(w + l for w, l in ann["record"].values()) <= 2 and all(w + l for w, l in ann["record"].values())
    assert len(d["room"]["champs"]) == 10 and all(c["name"] in d["faces"] for c in d["room"]["champs"])
    assert SUB not in str(d["room"]) and "SECRET" not in str(d)


def test_farm_is_only_shown_with_facts_and_never_for_the_support():
    pace = [8 * m for m in (0, 5, 10, 15, 20, 25, 30, 35, 40)]
    facts = {"cs": {f"{i}|*": pace for i in range(4)}, "rate": {}}
    g = [game(1, cs=260)]
    with_facts = collect(copy.deepcopy(g), BENCH, FULL_MAP, PRO, Faces(), tests={"farm": facts})["games"][0]["players"]
    assert [p["farm"] is None for p in with_facts] == [False] * 4 + [True] and with_facts[0]["farm"]["over"] == 260 - 8 * 29 and with_facts[0]["farm"]["kind"] == "extra"
    assert all(p["farm"] is None for p in data(g)["games"][0]["players"])


def test_the_parts_are_inside_the_page_and_cannot_close_their_tags():
    folder = Path(team_page.__file__).parent
    template = (folder / "team_page.html").read_text(encoding="utf-8")
    for mark, file in team_page.PARTS.items():
        text = (folder / file).read_text(encoding="utf-8")
        assert template.count(mark) == 1 and "</script" not in text.lower() and "<!--" not in text and SLOT not in text
