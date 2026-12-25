"""Checks on the draft review with made-up drafts where the answer is known."""

import time
import types

import numpy as np

import flexreview.research.collect_draft as cd
import flexreview.research.draft as d

INFO = {f"c{i}": {"tank": i % 5 == 0, "control": i % 3} for i in range(40)}


def drafts(n: int, rule, seed: int = 0) -> list[dict]:
    """Each seat has its own eight champions. `rule` gives blue's log-odds from the ten champions."""
    rng, out = np.random.default_rng(seed), []
    for k in range(n):
        picks = [f"c{s * 8 + rng.integers(8)}" for s in (0, 1, 2, 3, 4)] + [f"c{s * 8 + rng.integers(8)}" for s in (0, 1, 2, 3, 4)]
        out.append({"date": k, "win": bool(rng.random() < d.sigmoid(np.array(rule(picks)))), "champs": picks, "dealt": [[9, 1, 0] if int(c[1:]) % 2 else [1, 9, 0] for c in picks]})
    return out


def test_a_real_effect_is_found_and_no_effect_is_not(monkeypatch):
    monkeypatch.setattr(d, "CHECK", 2000)

    def tank(t):
        return any(INFO[c]["tank"] for c in t)

    real = d.run_checks(drafts(10000, lambda p: 0.9 * (tank(p[:5]) - tank(p[5:]))), INFO)["result"]["checks"]
    assert real["front line"]["pass"] and abs(real["front line"]["older"]["points"] + 21) < 3  # 0.9 in log-odds is 21 points
    none = d.run_checks(drafts(10000, lambda p: 0.0, 1), INFO)["result"]
    assert not any(c["pass"] for c in none["checks"].values()) and not none["strength"]["pass"]


def test_champion_strength_is_found_when_it_is_there(monkeypatch):
    monkeypatch.setattr(d, "CHECK", 2000)
    r = d.run_checks(drafts(10000, lambda p: 0.8 * (("c0" in p[:5]) - ("c0" in p[5:])) - 0.8 * (("c9" in p[:5]) - ("c9" in p[5:]))), INFO)
    assert r["result"]["strength"]["pass"] and r["facts"]["power"]["c0"] > 0.3 > -0.3 > r["facts"]["power"]["c9"]


def test_control_reads_the_tags_and_not_the_flavour_text():
    assert d.stops({"tooltip": "<status>Knocking Up</status> enemies", "description": ""}) and d.stops({"description": "Her third hit stuns."})
    assert not d.stops({"tooltip": "<status>Slowing</status> them. Taste their fear.", "description": "fear"})


def test_off_role_needs_enough_games():
    f = {"seat": {"a": {"0": 96, "4": 4}, "b": {"0": 9}}}
    assert d.off_role("a", 4, f) and not d.off_role("a", 0, f) and not d.off_role("b", 4, f)


GAIN = {"win": 900, "loss": 600, "gap_high": 400, "wins": 30, "losses": 30}


def mastery(n: int, weight: float, seed: int = 3, spread: tuple[float, float] = (3, 5.7)) -> list[dict]:
    """Drafts with points as Riot shows them after the game: 900 more for a win, 600 for a loss."""
    rng, out = np.random.default_rng(seed), []
    for k in range(n):
        pts = 10 ** rng.uniform(*spread, 10)
        gap = d.experience(pts[:5], 0)[0] - d.experience(pts[5:], 0)[0]
        win = bool(rng.random() < d.sigmoid(np.array(weight * gap)))
        out.append({"date": k, "win": win, "gap": gap, "players": [[float(p + (900 if (i < 5) == win else 600)), 100] for i, p in enumerate(pts)]})
    return out


def test_experience_passes_only_when_it_matters():
    good = d.run_experience(mastery(4000, 1.5), GAIN)
    assert good["pass"] and good["with the largest win bonus"]["holds"]
    r = d.run_experience(mastery(4000, 0.0), GAIN)
    assert not r["pass"] and not r["comfort passes"]


def test_points_from_the_win_itself_do_not_count():
    new = mastery(4000, 0.0, 5, (2.5, 4.5))  # no real effect, and players new enough for one game's points to show
    assert d.judge_experience(new, (700, 700))[0]["pass"]  # a flat amount leaves the result in
    r = d.run_experience(new, GAIN)
    assert not r["pass"] and not r["comfort passes"]


def test_a_perfect_model_can_miss_by_two_points_from_luck_alone():
    low, high = d.run_experience(mastery(4000, 0.5), GAIN)["gap a perfect model would show"]
    assert 1.5 < low < 2.5 < high  # so the plan's first, flat 2-point mark would fail good models


def test_old_games_are_refused_and_no_ids_are_kept(monkeypatch):
    from tests.test_collect import match

    m = match()
    m["info"]["gameCreation"] = 1000 * (time.time() - 3 * 86400)
    for i, p in enumerate(m["info"]["participants"]):
        p.update(championId=i, summonerLevel=50 + i)
    monkeypatch.setattr(cd, "champion_points", lambda server, key, who, champ, tries: 100 * champ)
    assert cd.draft_of(m, "GOLD", "k") is None
    m["info"]["gameCreation"] = 1000 * (time.time() - 3600)
    g = cd.draft_of(m, "GOLD", "k")
    assert g["champs"][0] == "C4" and g["players"][0] == [400, 54] and "secret" not in str(g)


def test_a_missing_mastery_drops_the_game(monkeypatch):
    from tests.test_collect import match

    m = match()
    m["info"]["gameCreation"] = 1000 * (time.time() - 3600)
    for i, p in enumerate(m["info"]["participants"]):
        p.update(championId=i, summonerLevel=50)
    monkeypatch.setattr(cd, "champion_points", lambda server, key, who, champ, tries: None if champ == 3 else 100)
    assert cd.draft_of(m, "GOLD", "k") is None


def test_strength_is_tested_on_top_of_experience():
    power, ds = {"a": 0.8, "b": -0.8}, mastery(4000, 1.0)
    rng = np.random.default_rng(9)
    for g in ds:
        g["champs"] = [str(rng.choice(["a", "b", "c"])) for _ in range(10)]
        s = sum(power.get(c, 0) * (1 if i < 5 else -1) for i, c in enumerate(g["champs"]))
        won, g["win"] = g["win"], bool(rng.random() < d.sigmoid(np.array(g["gap"] + s)))
        for i, p in enumerate(g["players"]):  # the points follow the new result
            p[0] += (300 if (i < 5) == g["win"] else 0) - (300 if (i < 5) == won else 0)
    assert d.run_experience(ds, GAIN, power)["strength added"]["pass"] and d.run_experience(ds, GAIN)["strength added"] is None


def test_a_test_runs_once(tmp_path, monkeypatch):
    import pytest

    (tmp_path / "reports" / "results").mkdir(parents=True)
    (tmp_path / "reports" / "results" / "draft_checks.json").write_text("{}")
    monkeypatch.setattr(d, "ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["draft", "checks"])
    with pytest.raises(SystemExit, match="already been run"):
        d.main()


def test_drafts_are_read_side_by_side_without_repeats(monkeypatch, tmp_path):
    """Forty players share twenty games: each game is kept once, the target is met exactly and nothing is asked for twice."""
    from flexreview.research.collect_ranked import Store, load_all

    asked = []

    def riot(host, path, key, **_):
        time.sleep(0.002)
        if path.endswith("/ids"):
            n = int(path.split("/")[-2])
            return [f"g{n % 20}", f"g{(n + 1) % 20}"]
        asked.append(path)
        return {"info": {"participants": [{"puuid": "100"}]}, "id": path}

    monkeypatch.setattr(cd, "riot", riot)
    monkeypatch.setattr(cd, "ladder", lambda key: [["GOLD", str(i)] for i in range(40)])
    monkeypatch.setattr(cd, "draft_of", lambda match, tier, key: {"id": match["id"], "patch": "16.24"})
    cd.collect(18, "k", Store(tmp_path, "k"))
    kept = [g["id"] for g in load_all(tmp_path)]
    assert len(kept) == len(set(kept)) == 18 and len(asked) == len(set(asked))


def test_each_server_is_paced_on_its_own(monkeypatch):
    import io
    from concurrent.futures import ThreadPoolExecutor

    from flexreview import pull_stack as ps

    calls = []

    class Reply(io.BytesIO):
        headers = types.MappingProxyType({})

    def opened(request, timeout):
        calls.append((request.host.split(".")[0], time.monotonic()))
        return Reply(b"[]")

    monkeypatch.setattr(ps, "PAUSE_S", 0.05)
    monkeypatch.setattr(ps, "_next", {})
    monkeypatch.setattr(ps.urllib.request, "urlopen", opened)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda i: ps.riot("sea" if i % 2 else "sg2", "/x", "k"), range(16)))
    for host in ("sea", "sg2"):
        at = sorted(t for h, t in calls if h == host)
        assert len(at) == 8 and at[-1] - at[0] >= 0.05 * 7 - 0.03  # never faster than the limit


def test_players_are_followed_three_steps_and_asked_once(monkeypatch, tmp_path):
    """Player n's only game also has player n + 1, so the chain from the listed player 0 ends three steps later."""
    from flexreview.research.collect_ranked import Store, load_all

    asked = []

    def riot(host, path, key, **_):
        if path.endswith("/ids"):
            asked.append(int(path.split("/")[-2]))
            return [f"g{asked[-1]}"]
        n = int(path.rsplit("g", 1)[1])
        return {"info": {"participants": [{"puuid": str(n)}, {"puuid": str(n + 1)}]}}

    monkeypatch.setattr(cd, "riot", riot)
    monkeypatch.setattr(cd, "ladder", lambda key: [["GOLD", "0"], ["GOLD", "0"]])
    monkeypatch.setattr(cd, "draft_of", lambda match, tier, key: {"tier": tier, "patch": "16.24"})
    cd.collect(99, "k", Store(tmp_path, "k"))
    assert [g["tier"] for g in load_all(tmp_path)] == ["GOLD", "GOLD~", "GOLD~~", "GOLD~~~"]
    assert asked[:4] == [0, 1, 2, 3] and set(asked[4:]) == {0}  # later rounds only ask the list again
