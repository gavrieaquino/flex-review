"""The order of the suggested picks: it has to follow what our own team still needs. Runs the page's own script in Node."""

import json
import re
import shutil
import subprocess

import pytest

from flexreview.paths import ROOT

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node to run the page's script")


def champ(id_, seat, dealt, tank=False, power=0.0):
    return {"id": id_, "name": id_, "power": power, "seats": [seat], "picked": [0.5 if i == seat else 0 for i in range(5)], "dealt": dealt, "tank": tank}


# Two champions a role, one physical and one magic, picked equally often. Only the top laners and one support are ever tanks.
CHAMPS = [champ("topTank", 0, [9000, 1000], True), champ("topMage", 0, [1000, 9000]), champ("jgAd", 1, [20000, 0]), champ("jgAp", 1, [0, 20000]), champ("midAd", 2, [20000, 0], power=0.02),
          champ("midAp", 2, [0, 20000]), champ("botAd", 3, [20000, 0]), champ("botAp", 3, [0, 20000]), champ("supTank", 4, [1000, 1000], True), champ("supMage", 4, [0, 9000])]
CHECKS = {"role": {"weight": -0.15, "often": 0.2}, "damage mix": {"weight": -0.12, "often": 0.1}, "front line": {"weight": -0.06, "often": 0.2}}
ROOM = {"champs": CHAMPS, "mix": 0.72, "checks": CHECKS, "roster": [{"name": "Ann", "pool": {"midAd": 60000, "midAp": 20000}}]}


def ask(code: str, room: dict = ROOM):
    page = (ROOT / "flexreview" / "team_page.html").read_text(encoding="utf-8")
    fit = re.search(r"  /\* Team fit:.*?(?=\n  function banOptions)", page, re.DOTALL).group(0)
    before = f"const room = {json.dumps(room)}, champ = new Map(room.champs.map(c => [c.id, c])), five = () => [null, null, null, null, null], WELL = 50000, known = p => p ? p.pool : {{}};\n" \
             "let table_ = { us: five(), who: five() }; const usedNow = () => new Set(table_.us.filter(Boolean)), playerAt = i => room.roster.find(p => p.name === table_.who[i]);\n"
    out = subprocess.run(["node", "-e", f"{before}{fit}\nconsole.log(JSON.stringify({code}))"], capture_output=True, text=True, encoding="utf-8", check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def options(team, seat, who=None):
    got = ask(f"(table_.us = {json.dumps(team)}, table_.who[{seat}] = {json.dumps(who)}, pickOptions({seat}).map(o => [o.c.id, o.about]))")
    return [x[0] for x in got], dict(got)


def test_an_empty_team_gets_the_strongest_pick_without_remarks():
    order, about = options([None] * 5, 2)
    assert order == ["midAd", "midAp"] and not any(about.values())


def test_the_order_turns_when_the_team_is_all_one_damage_type():
    order, about = options(["topTank", "jgAd", None, "botAd", "supTank"], 2)
    assert order == ["midAp", "midAd"]
    assert about["midAd"] == [[-1, "leaves us with nearly all physical damage"]]
    order, _ = options([None, "jgAd", None, "botAd", None], 2)  # and before the team is finished
    assert order == ["midAp", "midAd"]


def test_a_missing_tank_moves_tanks_up():
    order, about = options([None, "jgAd", "midAp", "botAd", "supMage"], 0)
    assert order[0] == "topTank" and [1, "gives us a tank"] in about["topTank"] and [-1, "leaves us with no tank"] in about["topMage"]
    _, about = options([None, "jgAd", "midAp", "botAd", "supTank"], 0)
    assert about["topTank"] == [] and about["topMage"] == []


def test_a_well_known_champion_still_comes_first():
    order, about = options(["topTank", "jgAd", None, "botAd", "supTank"], 2, "Ann")
    assert order == ["midAd", "midAp"] and about["midAd"]  # first, but with the warning


def test_the_risk_of_an_unfinished_team_matches_counting_every_finish():
    # Top and support open: the four finishes are equally likely.
    dealt = {c["id"]: c["dealt"] for c in CHAMPS}
    finishes = [[t, "jgAd", "midAd", "botAp", s] for t in ("topTank", "topMage") for s in ("supTank", "supMage")]
    share = [max(sum(dealt[c][k] for c in f) for k in (0, 1)) / sum(sum(dealt[c]) for c in f) for f in finishes]
    got = ask('risks([null, "jgAd", "midAd", "botAp", null])')
    assert got["damage mix"] == pytest.approx(sum(x > ROOM["mix"] for x in share) / 4)
    assert got["front line"] == pytest.approx(0.25)


def people(**roles):
    return {**ROOM, "side": 0, "usual": [0] * 5, "mastery": None, "roster": [{"name": n, "roles": r, "pool": {}, "low": {}} for n, r in roles.items()]}


def helpers(code: str, room: dict):
    page = (ROOT / "flexreview" / "team_page.html").read_text(encoding="utf-8")
    sums = re.search(r"  function wrongness\(.*?(?=\n  const percentOf)", page, re.DOTALL).group(0)
    who = re.search(r"  /\* Who plays what:.*?(?=\n  // Which seat each champion)", page, re.DOTALL).group(0)
    before = f"const room = {json.dumps(room)}, champ = new Map(room.champs.map(c => [c.id, c])), five = () => [null, null, null, null, null], known = p => p ? p.pool : {{}}, chanceOf = z => 1 / (1 + Math.exp(-z));\n" \
             "let table_ = { blue: true, us: five(), them: five(), usBans: five(), who: five() }; const usedNow = () => new Set([...table_.us, ...table_.them, ...table_.usBans].filter(Boolean)), playerAt = i => room.roster.find(p => p.name === table_.who[i]);\n"
    out = subprocess.run(["node", "-e", f"{before}{sums}\n{who}\nconsole.log(JSON.stringify({code}))"], capture_output=True, text=True, encoding="utf-8", check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_lineup_gives_everyone_the_role_that_fits_the_five():
    room = people(Ann=[0, 0, 30, 0, 0], Bo=[2, 0, 20, 0, 0], Cy=[0, 9, 0, 0, 0], Di=[0, 0, 0, 5, 5], Ed=[0, 0, 0, 0, 40], Flo=[0, 0, 0, 0, 0])
    assert helpers('lineup(["Ann", "Bo", "Cy", "Di", "Ed"])', room) == ["Bo", "Cy", "Ann", "Di", "Ed"]  # two mid laners: the one who also plays top moves
    assert helpers('lineup(["Ed", "Di", "Cy", "Bo", "Ann"])', room) == ["Bo", "Cy", "Ann", "Di", "Ed"]  # whoever was tapped first
    assert helpers('lineup(["Ann", "Nobody"])', room) == [None, None, "Ann", None, None]
    assert sorted(helpers('lineup(["Ann", "Flo", "Cy", "Di", "Ed"])', room)) == ["Ann", "Cy", "Di", "Ed", "Flo"]  # someone new still gets a seat


def test_the_best_change_is_one_the_player_knows_and_is_free():
    room = people(Ann=[0, 0, 9, 0, 0])
    room["roster"][0]["pool"] = {"midAd": 60000}
    team = '(table_.us = ["topTank", "jgAd", "midAp", "botAd", "supTank"], table_.them = ["topMage", "jgAp", null, "botAp", "supMage"], table_.who[2] = "Ann", '
    got = helpers(team + "bestChange())", room)
    assert (got["i"], got["from"], got["to"]) == (2, "midAp", "midAd")
    assert got["gain"] < 0  # it would make the team all physical, and the page then says nothing would have changed much
    assert helpers(team + 'table_.usBans[0] = "midAd", bestChange())', room) is None
    room["roster"][0]["pool"] = {}
    assert helpers(team + "bestChange())", room) is None
