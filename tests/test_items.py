"""Checks on the item rules with made-up games where the answer is known."""

import gzip
import json

import numpy as np
import pytest

import flexreview.research.items as it

ARMOUR, HEALTH, VEST, CLOTH, BOOTS, STEEL, SWIFT, WARD, HEAL_CUT, SWORD = 3143, 3084, 1031, 1029, 1001, 3047, 3009, 2055, 3123, 1037


def item(name: str, price: int, tags: str = "", depth: int = 1, parts: tuple = (), text: str = "", **stats) -> dict:
    return {"name": name, "gold": {"total": price}, "tags": tags.split(), "depth": depth, "from": [str(p) for p in parts], "description": text, "stats": stats}


RIOT = {CLOTH: item("Cloth", 300, "Armor", FlatArmorMod=15), VEST: item("Vest", 800, "Armor", 2, (CLOTH,), FlatArmorMod=40), ARMOUR: item("Omen", 2700, "Armor", 3, (VEST,), FlatArmorMod=75, FlatHPPoolMod=350),
        HEALTH: item("Steel heart", 3000, "Health", 3, FlatHPPoolMod=900), BOOTS: item("Boots", 300, "Boots"), STEEL: item("Steelcaps", 1200, "Boots Armor", 2, (BOOTS, CLOTH), FlatArmorMod=25),
        SWIFT: item("Swiftness", 1000, "Boots", 2, (BOOTS,)), WARD: item("Control Ward", 75, "Consumable Vision"), HEAL_CUT: item("Executioner", 800, "Damage", 2, text="applies <keyword>40% Wounds</keyword>", FlatPhysicalDamageMod=15),
        SWORD: item("Pickaxe", 875, "Damage", FlatPhysicalDamageMod=25)}
ITEMS = {"1.1": {k: it.describe_item(x) for k, x in RIOT.items()}}
KIND = {f"c{i}": "Fighter" for i in range(20)}
FACTS = {"kind": KIND, "usual": {c: [8, 2, 10] for c in KIND}, "physical": 0.7, "magic": 0.3, "healing": 40}


def games(n: int, gain: float, trap: float, seed: int = 0) -> list[dict]:
    """The gold lead wanders, pushed by a hidden difference in skill, and decides who wins. Every player finishes one armour or health item.
    `gain`: gold a minute the armour buyer's team gets for five minutes. `trap`: how much more teams that are ahead choose armour."""
    rng, out = np.random.default_rng(seed), []
    for k in range(n):
        minutes, skill, lead, push = int(rng.integers(24, 32)), rng.normal(0, 150), 0.0, np.zeros((2, 50))
        when, buys, total, frames = rng.uniform(10, 27, 10), [], np.full((2, 5), 500.0), []
        for m in range(minutes + 1):
            frames.append([[None, None, float(total[i // 5, i % 5]), float(total[i // 5, i % 5]), 0] for i in range(10)])
            for i in np.flatnonzero((when >= m) & (when < m + 1)):
                ours = lead if i < 5 else -lead
                armour = rng.random() < 1 / (1 + np.exp(-trap * ours / 1000))
                buys.append([round(60 * when[i]), int(i) + 1, "B", ARMOUR if armour else HEALTH, 0])
                push[i // 5, m + 1:m + 6] += gain * armour
            step = rng.normal(skill, 600) + push[0, m] - push[1, m]
            total += 400 + rng.normal(0, 40, (2, 5)) + np.array([[step / 10], [-step / 10]])
            lead = float(total[0].sum() - total[1].sum())
        win = bool(rng.random() < 1 / (1 + np.exp(-lead / 1500)))
        champs = [f"c{c}" for c in rng.choice(20, 10, replace=False)]
        out.append({"info": {"patch": "1.1", "date": k, "win": win, "minutes": minutes, "champs": champs, "dealt": [[8, 2, 0, 5]] * 10}, "frames": frames, "kills": [], "towers": [], "monsters": [],
                    "kill_gold": [], "inhibitors": [], "buys": sorted(b for b in buys if b[0] < 60 * minutes)})
    return out


def plain_gap(gs: list[dict]) -> float:
    """What a win-rate table would say: win rate with armour minus win rate with health, in points."""
    won: dict[int, list] = {ARMOUR: [], HEALTH: []}
    for g in gs:
        for b in g["buys"]:
            won[b[3]].append(g["info"]["win"] == (b[1] <= 5))
    return 100 * float(np.mean(won[ARMOUR]) - np.mean(won[HEALTH]))


def result(gs: list[dict]) -> dict:
    return it.run(lambda: iter(gs), ITEMS, KIND, learn=len(gs) * 4 // 5, check=len(gs) // 5)


def test_a_planted_effect_is_found():
    r = result(games(2500, gain=80, trap=0))["rules"]["armour"]
    assert r["pass"] and r["better"] == "first" and 1 < r["older"]["points"] < 4  # 2.2 on average over eight sets


def test_ahead_teams_buying_it_does_not_look_like_an_effect():
    gs = games(2500, gain=0, trap=1.5, seed=1)
    r = result(gs)["rules"]["armour"]
    assert plain_gap(gs) > 15  # a win-rate table is badly fooled
    assert not r["pass"] and r["older"]["low"] < 0 < r["older"]["high"] and abs(r["older"]["points"]) < 1.5


def test_a_real_effect_is_still_found_when_ahead_teams_buy_it():
    r = result(games(2500, gain=80, trap=1.5, seed=2))["rules"]["armour"]
    assert r["pass"] and r["better"] == "first" and 2 < r["older"]["points"] < 7


def test_nothing_is_found_when_nothing_is_there():
    r = result(games(2500, gain=0, trap=0, seed=3))
    assert not any(v["pass"] for v in r["rules"].values()) and r["model off by"] < 3


def test_a_game_that_ends_inside_the_window_counts_with_its_result():
    g = games(1, 0, 0)[0]
    g["info"]["minutes"], g["buys"] = 20, [[1100, 1, "B", ARMOUR, 0], [1100, 6, "B", HEALTH, 0], [700, 2, "B", ARMOUR, 0]]
    t = it.gather(iter([(0, g)]), ITEMS, FACTS, learn=False)
    s = it.scored(t, lambda z, _: np.full(len(z), 0.6), {0: True})
    by = {int(b[3]): m for b, m in zip(t["buys"], s["move"]) if b[0] == 0}
    assert by[0] == pytest.approx(40) and by[5] == pytest.approx(-40) and by[1] == pytest.approx(0)  # blue won, red lost, and the early buy is not touched


def test_no_game_judges_itself(monkeypatch):
    seen = []
    real = it.fit_simple
    monkeypatch.setattr(it, "fit_simple", lambda x, y, w: seen.append(len(x)) or real(x, y, w))
    result(games(300, 0, 0))
    assert len(seen) == it.FOLDS + 1 and all(n < seen[-1] for n in seen[:-1])


def test_undone_buys_and_used_up_parts_are_not_held():
    rows = [[100, 1, "B", CLOTH, 0], [101, 1, "B", CLOTH, 0], [300, 1, "B", ARMOUR, 0], [305, 1, "U", ARMOUR, 0], [310, 1, "B", VEST, 0], [900, 1, "S", VEST, 0], [905, 1, "U", 0, VEST], [1000, 1, "S", CLOTH, 0]]
    b = it.Bag(rows, ITEMS["1.1"])
    assert b.before(200) == [CLOTH, CLOTH] and sorted(b.before(950)) == [CLOTH, VEST] and b.before(2000) == [VEST]
    assert [v[1] for v in b.visits()] == [[CLOTH, CLOTH], [VEST]]


def chosen(new: list[int], held: tuple = (), role: int = 0, enemy: tuple = (0.8, 50), healed: bool = False, sec: float = 700) -> dict:
    x = ITEMS["1.1"]
    return {r: (a, b) for r, a, b in it.options(role, "c1", [x[i] for i in new], [x[i] for i in held], enemy, 0, healed, 0, sec, FACTS)}


def test_each_rule_reads_the_shop_visit():
    assert chosen([ARMOUR])["armour"] == (True, True) and chosen([HEALTH], enemy=(0.5, 0))["armour"] == (False, False)
    assert chosen([STEEL], (BOOTS,)) == {"boots": (True, True), "boots first": (True, True)} and chosen([SWIFT], (BOOTS,))["boots"] == (False, True)
    assert "boots" not in chosen([STEEL], (SWIFT,)) and "boots first" not in chosen([STEEL], (BOOTS, HEALTH))
    assert chosen([HEAL_CUT])["anti-heal"] == (True, True) and chosen([SWORD])["anti-heal"] == (False, True) and "anti-heal" not in chosen([HEAL_CUT], healed=True)
    assert chosen([SWORD, WARD], role=4)["control ward"] == (True, True) and "control ward" not in chosen([WARD], role=4)


def test_the_real_run_is_locked(monkeypatch, tmp_path):
    monkeypatch.setattr(it.sys, "argv", ["items", "test"])
    monkeypatch.setattr(it, "RESULT", tmp_path / "r.json")
    monkeypatch.setattr(it, "RAW", tmp_path)
    monkeypatch.setattr(it, "FROZEN", False)
    with pytest.raises(SystemExit, match="not frozen"):
        it.main()
    monkeypatch.setattr(it, "FROZEN", True)
    monkeypatch.setattr(it, "catalogue", lambda p: ITEMS)
    monkeypatch.setattr(it, "classes", lambda: KIND)
    (tmp_path / "part_00001.jsonl.gz").write_bytes(gzip.compress("\n".join(json.dumps(g) for g in games(5, 0, 0)).encode()))
    with pytest.raises(SystemExit, match="needs 20,000"):
        it.main()


def test_results_are_dropped_on_reading(monkeypatch, tmp_path):
    monkeypatch.setattr(it, "RAW", tmp_path)
    (tmp_path / "part_00001.jsonl.gz").write_bytes(gzip.compress(json.dumps(games(1, 0, 0)[0]).encode()))
    assert "win" not in next(it.saved(results=False)())["info"] and "win" in next(it.saved(results=True)())["info"]


def test_detectable_effect_passes_four_times_in_five():
    d = it.detectable(0.3, 0.6)
    rng = np.random.default_rng(0)
    old, new = rng.normal(d, 0.3, 100000), rng.normal(d, 0.6, 100000)
    assert np.mean((old > it.WIDE * 0.3) & (new >= old / 2)) == pytest.approx(0.8, abs=0.01)
