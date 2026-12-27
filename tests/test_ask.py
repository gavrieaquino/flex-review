"""The question box (flexreview/ask.js), run with Node on made-up games."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node to run the page's script")
ROLES = ["top", "jungle", "mid", "bot", "support"]
RUN = """
const fs = require("fs"), { data, chats } = JSON.parse(fs.readFileSync(0, "utf8"));
const ask = new Function(fs.readFileSync(process.argv[1], "utf8") + "; return makeAsk")()(data, new Date("2026-12-26T20:00"));
console.log(JSON.stringify(chats.map(({ me, say }) => { let memory = { me }; return say.map(q => { const a = ask(q, memory); memory = a.memory; return a; }); })));
"""


def game(n: int, win: bool, first: str = "Jax", foe: str = "Darius", names=("Ann", "Ben", "will win", "Dee", "Sub"), blue=True, minutes=30) -> dict:
    champs = [first, "Vi", "Ahri", "Jinx", "Lulu"]
    stat = [{"label": "Gold at 15", "you": f"6,{n:03d}", "pro": "6,133", "shade": 0}, {"label": "Early deaths", "you": "2", "pro": "0.7", "shade": -1}]
    return {"id": n, "win": win, "when": f"{26 - n // 4} December 2026", "minutes": minutes, "headline": "Won from 20%" if win else "Lost from 80%", "score": [["Dragons", 3, 1]],
            "team": [{"name": a, "role": r, "champ": c, "mine": a != "Sub"} for a, r, c in zip(names, ROLES, champs)], "against": [foe, "Sejuani", "Zed", "Ashe", "Thresh"],
            "chance": [50, 20, 90], "swings": [{"at": "20:00", "good": win, "title": "Took Baron" if win else "Lost Baron", "before": 40, "after": 90 if win else 5, "start": 1, "from": 0, "to": 1}],
            "first": None, "habits": [{"label": "Times caught alone", "us": "4", "them": "2", "shade": -1}], "firsts": [{"label": "First dragon", "us": win, "pro": "62%"}], "draft": {"blue": blue},
            "players": [{"name": a, "role": r, "champ": c, "kda": [n, 2, 5], "work": [], "good": [], "stats": stat} for a, r, c in zip(names, ROLES, champs)]}


def data() -> dict:
    games = [game(n, win=n % 3 == 0, first="Jax" if n < 10 else "Kha'Zix", foe="Darius" if n % 2 else "Jayce", blue=n % 2 == 0, minutes=25 + n) for n in range(24)]
    people = [{"name": a, "role": r, "games": 24, "stats": [{"label": "Early deaths", "you": "2", "pro": "0.7", "shade": -1}], "work": [{"text": "Early deaths: 2, pro average 0.7. First target: 1.", "tip": "back off sooner."}],
               "champions": [{"champ": "Jax", "role": r, "games": 10, "wins": 4, "losses": 6, "mastery": 12345}], "twin": {"pro": {"name": "Zeus", "team": "T"}, "watch": []}} for a, r in zip(("Ann", "Ben", "will win", "Dee"), ROLES)]
    return {"games": games, "players": people, "faces": {"Jayce": "", "Akali": "", "Master Yi": ""}, "streak": {"now": 1, "best": 4}, "practice": {"name": "CS at 15 minutes", "start": 102, "target": 108, "level": 105, "played": 15, "of": 20, "verdict": None, "tip": "Push the wave."}, "patterns": {}}


def talk(*say: str, me: str | None = None) -> list[dict]:
    out = subprocess.run(["node", "-e", RUN, str(ROOT / "flexreview" / "ask.js")], input=json.dumps({"data": data(), "chats": [{"me": me, "say": say}]}), capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)[0]


def says(*say: str, me: str | None = None) -> list[str]:
    return [a["say"] for a in talk(*say, me=me)]


def test_records_are_counted_from_the_games():
    assert says("what's our record?", "how do we do against darius", "win rate on jax", "Ann on khazix") == [
        "We won 8 of 24 games (33%).", "We won 4 of 12 games against Darius.", "We won 4 of 10 games on Jax.", "Ann won 4 of 14 games on Kha'Zix."]


def test_a_follow_up_changes_one_part():
    assert says("how do we do against Darius", "and Jayce?", "and on blue side?") == [
        "We won 4 of 12 games against Darius.", "We won 4 of 12 games against Jayce.", "We won 4 of 12 games against Jayce on blue side."]


def test_the_rest_is_the_games_before_for_the_last_ones():
    a = talk("how did the last 10 games go")[0]
    assert a["say"] == "We won 4 of 10 games, over the last 10."
    assert a["lines"] == ["In the games before that: 4 of 14 games."]


def test_a_players_own_goal():
    d = data()
    d["players"][0]["goals"] = [{"title": "At most 1 death before minute 15", "tip": "Back off.", "role": "top", "of": 10, "done": [{"id": 1, "hit": True, "text": ""}, {"id": 2, "hit": False, "text": ""}], "before": [12, 30], "waiting": 0, "verdict": None, "now": True}]
    d["players"][0]["goals"].insert(0, {**d["players"][0]["goals"][0], "title": "Old", "now": False})
    d["players"][3]["goals"] = [d["players"][0]["goals"][1], {**d["players"][0]["goals"][1], "title": "Buy at least 3 control wards", "done": [], "waiting": 4}]
    out = subprocess.run(["node", "-e", RUN, str(ROOT / "flexreview" / "ask.js")], input=json.dumps({"data": d, "chats": [{"me": "Ann", "say": ["am I hitting my goal?"]}, {"me": "Ben", "say": ["what is my goal"]}, {"me": "Dee", "say": ["what are my goals"]}]}), capture_output=True, text=True, encoding="utf-8", check=True)
    [[mine], [none], [both]] = json.loads(out.stdout)
    assert both["say"] == "You have 2 goals." and both["lines"] == ["At most 1 death before minute 15. Hit in 1 of 2 games. Before: 12 of 30.",
                                                                    "Buy at least 3 control wards. Starts after our team practice, in 4 games. Before: 12 of 30."]
    assert mine["say"] == "At most 1 death before minute 15." and mine["lines"] == ["Hit in 1 of 2 games, out of 10.", "Before: 12 of 30."]
    assert none["say"] == "You have no goal on the page yet." and says("what is our goal?")[0].startswith("We're working on")


def test_a_name_made_of_common_words():
    a = talk("how does will win do", "how can we win more", "what should Ann work on", "what about will win")
    assert a[0]["say"] == "will win won 8 of 24 games (33%), mostly mid."
    assert not a[1]["say"].startswith("will win")
    assert a[3]["rule"] == "work" and a[3]["memory"]["q"]["players"] == ["will win"]


def test_i_needs_a_name_and_keeps_it():
    first = talk("what should I work on?")[0]
    assert first["pickMe"] and first["pick"] == ["Ann", "Ben", "will win", "Dee"]
    a = talk("I'm Ben", "what should I work on?")
    assert a[1]["memory"]["me"] == "Ben" and a[1]["say"] == "Early deaths: 2, pro average 0.7."


def test_what_are_we_working_on_is_the_practice_goal():
    assert says("What are we working on?") == ["We're working on CS at 15 minutes."] == says("what are we practising")


def test_thousands_are_read_as_thousands():
    assert "6,012" in talk("how much gold do I have at 15", me="Ann")[0]["say"]


def test_an_unknown_name_is_said():
    assert 'I didn\'t recognise "bob"' in talk("how does bob do on jax")[0]["note"]


def test_small_misspellings_and_words_that_only_look_like_champions():
    assert "Kha'Zix" in says("win rate on khazixx")[0]
    assert "Master Yi" not in says("what is mastery")[0]


@pytest.mark.parametrize("question", ["what's the weather", "asdf", "should we surrender", "write me a poem", "what rank are we", "will we win tomorrow"])
def test_what_it_does_not_know_it_says(question):
    assert says(question)[0].startswith("I can't")


@pytest.mark.parametrize("question", ["who is the worst player", "who feeds", "whose fault was it", "who carries us"])
def test_we_are_not_ranked(question):
    assert says(question) == ["I don't rank us against each other."]


def test_no_help_during_a_game():
    assert says("who are we against") == ["I only know finished games."]
    assert talk("who should we ban")[0]["say"] == "The Draft room does that."


def test_why_we_lost_when_we_won():
    assert says("why did we lose the last game", "what happened in the last loss") == ["We won the last one. Won from 20%, 25 minutes, 26 December 2026.", "Lost from 80%, 26 minutes, 26 December 2026."]


def test_a_sub_is_never_named():
    text = json.dumps([talk(q) for q in ("who plays support", "most kills in a game", "best duo", "what are our best champions")])
    assert '"Sub"' not in text and "Sub " not in text


def test_no_games_and_no_question():
    out = subprocess.run(["node", "-e", RUN, str(ROOT / "flexreview" / "ask.js")], input=json.dumps({"data": {}, "chats": [{"say": ["our record", ""]}]}), capture_output=True, text=True, encoding="utf-8", check=True)
    assert [a["say"] for a in json.loads(out.stdout)[0]] == ["There are no games to ask about yet.", "Type a question first."]
