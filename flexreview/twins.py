"""Which pro plays most like each of us, and who to look up for each champion.

The rules were fixed in docs/plans/throws_deaths_replay.md before any match was seen. A number is compared with everyone else in the same
role at the same level first, so a match is about style, not skill. Pros come from data/pro_styles.json (flexreview.research.pro_styles).
"""

from __future__ import annotations

from collections import Counter

import numpy as np

from flexreview.players import numbers
from flexreview.timeline import ROLES

STYLE = {"cs": ("farm more", "farm less"), "cs15": ("farm more in lane", "farm less in lane"), "deaths15": ("die more early", "die less early"),
         "deaths": ("die more", "die less"), "share": ("join more kills", "join fewer kills"), "vision": ("ward more", "ward less")}
FARM = ("cs", "cs15")
NEED, GAMES, PLAYED, CHAMPS, OURS = 10, 20, 3, 5, 2  # our games in the role; a pro's games; a pro's games on the champion; champions listed; our games on one


def parts(role: str) -> list[str]:
    return [k for k in STYLE if role != "sup" or k not in FARM]


def styles(games: list[dict]) -> dict[tuple[str, str], tuple[int, dict]]:
    """(name, role) -> games and how far each number leans from everyone in that role in our games, in standard deviations."""
    rows: dict[str, list] = {r: [] for r in ROLES}
    for g in games:
        info, us = g["info"], 0 if g["info"]["blue"] else 5
        for i in range(10):
            ours = us <= i < us + 5 and info["roster"][i - us]
            rows[ROLES[i % 5]].append((info["names"][i - us] if ours else None, numbers(g, info.get("stats"), i)))
    out = {}
    for role, all_ in rows.items():
        level = {k: (np.mean(v), max(np.std(v), 1e-6)) for k in parts(role) if len(v := [a[k] for _, a in all_ if k in a]) > 1}
        for name in {n for n, _ in all_ if n}:
            mine = [a for n, a in all_ if n == name]
            out[name, role] = (len(mine), {k: float((np.mean(v) - m) / s) for k, (m, s) in level.items() if (v := [a[k] for a in mine if k in a])})
    return out


def apart(a: dict, b: dict, role: str) -> float:
    both = [k for k in parts(role) if k in a and k in b]
    return float(np.sqrt(np.mean([(a[k] - b[k]) ** 2 for k in both]))) if both else float("inf")


def alike(a: dict, b: dict, role: str) -> list[str]:
    """Up to two numbers where both lean the same way the most, without saying two things about the same habit."""
    lean = sorted((k for k in parts(role) if k in a and k in b and a[k] * b[k] > 0), key=lambda k: -min(abs(a[k]), abs(b[k])))
    kept: list[str] = []
    for k in lean:
        if not any({k, x} in ({"cs", "cs15"}, {"deaths", "deaths15"}) for x in kept):
            kept.append(k)
    return [STYLE[k][0 if a[k] > 0 else 1] for k in kept[:2]]


def twin(name: str, role: str, style: tuple[int, dict] | None, champs: list[tuple[str, str]], pros: list[dict]) -> dict | None:
    """`champs` is (key, shown name) for the champions our player had at least twice in this role, most played first."""
    if not style or style[0] < NEED:
        return None
    near = sorted((p for p in pros if p["role"] == role and p["games"] >= GAMES), key=lambda p: apart(style[1], p["style"], role))
    best = next((p for p in near if any(p["champs"].get(k, 0) >= PLAYED for k, _ in champs)), None)

    def who(p: dict, key: str | None = None) -> dict:
        return {"name": p["name"], "team": p["team"], **({"games": p["champs"][key]} if key else {})}

    watch = []
    for key, shown in champs[:CHAMPS]:
        p = next((p for p in near if p["champs"].get(key, 0) >= PLAYED), None) or max((p for p in near if p["champs"].get(key)), key=lambda p: p["champs"][key], default=None)
        watch.append({"champ": shown, "pro": who(p, key) if p else None})
    return {"pro": who(best) if best else None, "alike": alike(style[1], best["style"], role) if best else [], "watch": watch}


def data(games: list[dict], people: list[dict], shown: dict[str, str], role_keys: dict[str, str], key_of: object, pros: list[dict] | None) -> dict[str, dict | None]:
    """A twin for each player on the page. `shown` turns champion keys into names; `role_keys` turns the page's role names into ours."""
    if not pros:
        return {}
    all_, out = styles(games), {}
    for p in people:
        role = role_keys[p["role"]]
        played: Counter = Counter()
        for c in p["champions"]:
            if c["role"] == p["role"]:
                played[key_of(c["champ"])] += c["games"]
        out[p["name"]] = twin(p["name"], role, all_.get((p["name"], role)), [(k, shown[k]) for k, n in played.most_common() if n >= OURS and k in shown], pros)
    return out
