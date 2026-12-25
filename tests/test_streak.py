"""Checks on the win streak, with made-up games."""

from flexreview.streak import result, streak, update

OURS = {"a", "b", "c", "d"}


def match(n: int, win: bool = True, queue: int = 440, remake: bool = False, date: int = 1, other: int = 0) -> dict:
    side = [{"puuid": p, "teamId": 200, "win": win} for p in (sorted(OURS)[:n] + list("vwxyz"))[:5]]
    them = [{"puuid": p, "teamId": 100, "win": not win} for p in (sorted(OURS)[n:n + other] + list("VWXYZ"))[:5]]
    return {"info": {"queueId": queue, "gameCreation": date, "participants": [{**p, "gameEndedInEarlySurrender": remake} for p in them + side]}}


def test_only_ranked_flex_with_three_of_us_on_one_team_counts():
    assert result(match(3), OURS) == {"date": 1, "win": True, "together": 3} and result(match(4, win=False), OURS)["win"] is False
    assert result(match(2), OURS) is None and result(match(2, other=1), OURS) is None  # three of us, but not together
    assert result(match(3, queue=420), OURS) is None and result(match(4, queue=400), OURS) is None and result(match(3, remake=True), OURS) is None


def test_the_streak_counts_back_from_the_newest_game():
    def played(text: str) -> dict:
        return {str(-i): {"date": i, "win": c == "W"} for i, c in enumerate(text)} | {"x": None}

    assert streak(played("WWWLWW")) == {"now": 2, "best": 3, "games": 6, "date": 5}
    assert streak(played("WWL"))["now"] == 0 and streak(played("LWWW"))["now"] == 3 and streak({"x": None}) is None


def test_each_game_is_asked_for_once(tmp_path):
    asked, games = [], {"A": match(3, date=1), "B": match(2, date=2), "C": None}

    def fetch(m: str) -> dict | None:
        asked.append(m)
        return games[m]

    for _ in range(2):
        update(list(games), OURS, fetch, tmp_path / "s.json")
    assert asked == ["A", "B", "C", "C"]  # a game Riot couldn't give is tried again
