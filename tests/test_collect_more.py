"""The drafts-only collector: what it keeps, and that a game is never read twice."""

import json

from flexreview.research import collect_more, collect_ranked
from flexreview.research.collect_ranked import Store, load_all


def match(version="16.24.1", seconds=1800):
    roles = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"]
    parts = [{"participantId": i + 1, "teamId": 100 if i < 5 else 200, "teamPosition": roles[i % 5], "win": i < 5, "championName": f"C{i}", "championId": i, "puuid": f"secret{i}", "riotIdGameName": "Someone",
              **{f"item{k}": 0 for k in range(7)}, "physicalDamageDealtToChampions": 1, "magicDamageDealtToChampions": 2, "trueDamageDealtToChampions": 3, "totalHeal": 4} for i in range(10)]
    teams = [{"teamId": t, "bans": [{"championId": t + k, "pickTurn": k} for k in range(5)]} for t in (200, 100)]
    return {"info": {"queueId": collect_more.FLEX, "gameDuration": seconds, "gameVersion": version, "gameCreation": 5, "participants": parts, "teams": teams}}


def test_a_draft_keeps_no_names_or_ids():
    d = collect_more.draft_of(match(), "GOLD")
    assert d["champs"] == [f"C{i}" for i in range(10)] and d["win"] is True and d["bans"][0][0] == 100 and len(d["dealt"]) == 10
    assert "secret" not in json.dumps(d) and "Someone" not in json.dumps(d)
    assert collect_more.draft_of(match(seconds=300), "GOLD") is None


def test_each_game_is_read_once_and_old_patches_stop_a_player(tmp_path, monkeypatch):
    asked = []

    def riot(host, path, key, tries=5, **query):
        assert host == "americas"
        if path.endswith("/ids"):
            return ["A", "B", "OLD", "OLDER"]
        asked.append(path.rsplit("/", 1)[1])
        return match("16.1.1" if "OLD" in path else "16.24.1")

    monkeypatch.setattr(collect_more, "riot", riot)
    monkeypatch.setattr(collect_more, "ladder", lambda key, place, tiers: [["GOLD", "p1"], ["GOLD", "p2"]])
    store = Store(tmp_path, "k")
    collect_more.collect("na1", "k", store, ["16.24", "16.23"], lambda: False)  # stops by itself: the second round has nothing new
    assert sorted(set(asked)) == sorted(asked) and {"A", "B"} <= set(asked)
    assert len(load_all(tmp_path)) == 2 and Store(tmp_path, "k").saved == 2


def test_players_come_from_every_rank_up_to_challenger(monkeypatch):
    def riot(host, path, key, tries=5, **query):
        if "by-queue" in path:
            return {"entries": [{"puuid": path.split("/")[4]}, {"puuid": "away", "inactive": True}]}
        return [{"puuid": path.split("/")[-2]}]

    monkeypatch.setattr(collect_ranked, "riot", riot)
    found = collect_ranked.ladder("k", "na1", collect_more.RANKS)
    assert {t: who for t, who in found} == {"GOLD": "GOLD", "PLATINUM": "PLATINUM", "EMERALD": "EMERALD", "DIAMOND": "DIAMOND", "MASTER": "masterleagues", "GRANDMASTER": "grandmasterleagues", "CHALLENGER": "challengerleagues"}
    assert {t for t, _ in collect_ranked.ladder("k")} == set(collect_ranked.TIERS)  # the older collector is unchanged
