"""Live draft: what is taken from champion select, and what is left out on purpose."""

import json
import threading
import urllib.error
import urllib.request

import pytest

from flexreview import live_draft

CHAMPS = {n: f"c{n}" for n in range(1, 40)}
STACK = {"ann#one": "Ann", "bob#two": "Bob"}


def player(cell, role, champ=0, name="Stranger", tag="X", seen="VISIBLE", team=2):
    return {"cellId": cell, "assignedPosition": role, "championId": champ, "gameName": name, "tagLine": tag, "nameVisibilityType": seen, "team": team}


def act(cell, kind, champ, ally, done=False):
    return {"actorCellId": cell, "type": kind, "championId": champ, "isAllyAction": ally, "completed": done, "isInProgress": not done}


def select(**more):
    mine = [player(5, "top", 1, "Ann", "One"), player(6, "utility"), player(7, "bottom"), player(8, "jungle", 0, "Bob", "Two"), player(9, "middle")]
    theirs = [player(i, "", c, team=1) for i, c in enumerate([11, 0, 0, 0, 0])]
    actions = [[act(0, "ban", 20, False, True), act(5, "ban", 21, True, True), act(6, "ban", -1, True, True)], [act(1, "pick", 12, False)], [act(8, "pick", 3, True), act(7, "pick", 0, True)]]
    return {"queueId": 440, "localPlayerCellId": 7, "myTeam": mine, "theirTeam": theirs, "actions": actions, **more}


def test_seats_bans_players_and_turn():
    d = live_draft.draft_of(select(), CHAMPS, STACK)
    assert d["us"] == ["c1", "c3", None, None, None]  # a locked pick, and our own hover
    assert d["usBans"] == ["c21"] and d["themBans"] == ["c20"] and d["blue"] is False
    assert d["who"] == ["Ann", "Bob", None, None, None]
    assert d["turn"] == ["pick", 3]  # two of us pick at once: the one at this PC comes first


def test_what_the_other_team_hovers_is_left_out():
    assert live_draft.draft_of(select(), CHAMPS, STACK)["them"] == ["c11"]  # c12 is only hovered


def test_hidden_players_are_not_looked_up_and_strangers_are_not_passed_on():
    s = select()
    s["myTeam"][0]["nameVisibilityType"] = "HIDDEN"
    d = live_draft.draft_of(s, CHAMPS, STACK)
    assert d["who"][0] is None and "Stranger" not in json.dumps(d)


def test_a_new_champion_and_a_queue_without_roles():
    s = select()
    s["myTeam"][0]["championId"] = 999
    for p in s["myTeam"]:
        p["assignedPosition"] = ""
    d = live_draft.draft_of(s, CHAMPS, STACK)
    assert d["new"] == 1 and d["us"] == [None, None, None, "c3", None]


def test_only_this_pc_gets_an_answer(tmp_path):
    page = tmp_path / "page.html"
    page.write_text("hello")
    state = {"now": ("draft", select())}
    server = live_draft.serve(lambda: state["now"], CHAMPS, STACK, page, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def get(path, **headers):
        return urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", headers=headers), timeout=5)

    try:
        assert get("/").read() == b"hello"
        r = get("/live")
        assert json.load(r)["draft"]["them"] == ["c11"] and "Access-Control-Allow-Origin" not in r.headers
        state["now"] = ("draft", select(queueId=450))
        assert json.load(get("/live")) | {"page": 0} == {"state": "other", "draft": None, "page": 0}
        for path, headers in (("/live", {"Host": "evil.example"}), ("/../stack.json", {})):
            with pytest.raises(urllib.error.HTTPError):
                get(path, **headers)
    finally:
        server.shutdown()
        server.server_close()


def test_no_client_means_closed(tmp_path):
    assert live_draft.session(tmp_path) == ("closed", None)
