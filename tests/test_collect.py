"""Checks for the ranked collector on made-up matches. Nothing here calls Riot."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import collect_ranked as c
from pull_stack import POSITIONS


def match(version: str = "16.24.1.2", minutes: int = 25) -> dict:
    ps = [{"participantId": i + 1, "puuid": f"secret{i}", "riotIdGameName": f"secretname{i}", "teamId": 100 if i < 5 else 200, "teamPosition": POSITIONS[4 - i % 5], "win": i < 5,
           "championName": f"C{i}", **{f"item{k}": 1000 + k for k in range(7)}, "physicalDamageDealtToChampions": i, "magicDamageDealtToChampions": 0,
           "trueDamageDealtToChampions": 0, "totalHeal": 0} for i in range(10)]
    return {"info": {"queueId": 440, "gameDuration": minutes * 60, "gameVersion": version, "gameCreation": 1, "participants": ps}}


def timeline() -> dict:
    row = {str(i): {"participantId": i, "position": {"x": 1, "y": 2}, "totalGold": 500 + i, "xp": 0, "minionsKilled": 1, "jungleMinionsKilled": 0} for i in range(1, 11)}
    events = [{"type": "ITEM_PURCHASED", "timestamp": 61000, "participantId": 1, "itemId": 3078}, {"type": "ITEM_UNDO", "timestamp": 62000, "participantId": 1, "beforeId": 3078, "afterId": 0},
              {"type": "WARD_PLACED", "timestamp": 1, "creatorId": 1},
              {"type": "CHAMPION_KILL", "timestamp": 80000, "killerId": 6, "victimId": 1, "bounty": 300, "shutdownBounty": 150, "position": {"x": 3, "y": 4}},
              {"type": "BUILDING_KILL", "timestamp": 90000, "buildingType": "INHIBITOR_BUILDING", "teamId": 200, "killerId": 1}]
    return {"info": {"frames": [{"participantFrames": row, "events": events}]}}


def test_a_match_is_kept_in_role_order_without_anyone_named():
    g = c.slim(match(), timeline(), "GOLD")
    assert g["info"]["patch"] == "16.24" and g["info"]["win"] is True
    assert g["info"]["champs"][:5] == ["C4", "C3", "C2", "C1", "C0"]  # Riot's order here was support first
    assert g["buys"] == [[61, 5, "B", 3078, 0], [62, 5, "U", 3078, 0]]
    assert g["frames"][0][4] == [1, 2, 501, 0, 1]
    assert g["inhibitors"] == [[90, 100]] and g["kill_gold"] == [[80, 5, 300, 150]]  # participant 1 sits in seat 5
    assert "secret" not in json.dumps(g)


def test_remakes_are_dropped():
    assert c.slim(match(minutes=4), timeline(), "GOLD") is None


class FakeRiot:
    """Three players with four matches each; one match is shared, and the oldest are from an old patch."""

    def __init__(self, die_after: int = 10**9) -> None:
        self.calls, self.die_after = 0, die_after

    def __call__(self, host, path, key, tries=5, **q):
        self.calls += 1
        if self.calls > self.die_after:
            raise SystemExit("Riot refused the key.")
        if "/entries/" in path:
            return [{"puuid": p} for p in ("a", "b", "c")] if "GOLD/I" in path and path.endswith("/I") else []
        if path.endswith("/ids"):
            who = path.split("/")[-2]
            return ["SG2_1", *(f"SG2_{who}{i}" for i in range(2, 5))]
        return timeline() if path.endswith("timeline") else match("16.22.1" if path.endswith("4") else "16.24.1")


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "HERE", tmp_path)
    out = tmp_path / "data" / "ranked"
    out.mkdir(parents=True)
    (out / "versions.json").write_text('["16.24.1", "16.23.1", "16.22.1"]')
    monkeypatch.setattr(c, "PART", 2)
    return out


def test_collects_each_match_once_and_forgets_the_players(folder, monkeypatch):
    monkeypatch.setattr(c, "riot", FakeRiot())
    c.collect(7, "k", c.Store(folder))
    assert len(c.load_all(folder)) == 7  # the shared match once, plus two recent ones each
    state = json.loads((folder / "state.json").read_text())
    assert state["players"] == [] and state["saved"] == 7


@pytest.mark.parametrize("die_after", [52, 53, 54, 55, 56, 60])  # some of these land between a match and its timeline
def test_resumes_after_the_key_dies_without_losing_or_repeating_games(folder, monkeypatch, die_after):
    first = c.Store(folder)
    monkeypatch.setattr(c, "riot", FakeRiot(die_after=die_after))
    with pytest.raises(SystemExit):
        c.collect(7, "k", first)
    first.flush()
    assert 0 < first.saved < 7
    monkeypatch.setattr(c, "riot", FakeRiot())
    c.collect(7, "k", c.Store(folder))
    state = json.loads((folder / "state.json").read_text())
    assert len(c.load_all(folder)) == state["saved"] == 7 and state["seen"].count("SG2_1") == 1


def test_stops_when_there_is_nothing_new_to_read(folder, monkeypatch):
    monkeypatch.setattr(c, "riot", FakeRiot())
    c.collect(50, "k", c.Store(folder))
    assert len(c.load_all(folder)) == 7


def test_a_new_key_drops_the_old_player_list_but_keeps_the_games(folder):
    old = c.Store(folder, "old")
    old.players, old.new, old.seen = [["GOLD", "a"]], [{"x": 1}], {"SG2_1"}
    old.flush()
    assert c.Store(folder, "old").players == [["GOLD", "a"]]
    new = c.Store(folder, "new")
    assert (new.players, new.saved, new.seen) == ([], 1, {"SG2_1"})
    assert "old" not in (folder / "state.json").read_text()
