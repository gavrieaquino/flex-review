"""Who had more farm than usual in a game, whether it came at team mates' cost, and what damage came out of the gold.

The usual numbers come from nearby-rank games on the same champion and role (research/farm.py). Rules: docs/plans/farm.md.
"""

from __future__ import annotations

from bisect import bisect_left

MINUTES, NEED = (0, 5, 10, 15, 20, 25, 30, 35, 40), 50  # when farm is looked up, and the games a champion needs in a role
OVER, LOW, HIGH = 20, 33, 67  # CS that counts as more or less than usual, and the marks for low and high damage


def usual_cs(facts: dict, seat: int, champ: str, minute: float) -> float | None:
    """The usual CS at any minute, drawn straight between the saved ones, or None past the last minute with enough games."""
    for key in (f"{seat}|{champ}", f"{seat}|*"):
        row = facts["cs"].get(key)
        if not row:
            continue
        k = min(int(minute // 5), len(MINUTES) - 2)
        a, b = row[k], row[k + 1]
        if a is not None and b is not None:
            return a + (b - a) * (minute - MINUTES[k]) / 5  # after minute 40 it carries on at the same pace
    return None


def farm(cs: list[int], gold: list[int], damage: list[int], champs: list[str], minute: float, facts: dict) -> list[dict | None]:
    """For our five, top to support. The support is left out: they aren't there to farm."""
    want = [usual_cs(facts, i, c, minute) for i, c in enumerate(champs[:4])]
    if any(w is None for w in want):
        return [None] * 5
    over = [round(c - w) for c, w in zip(cs, want)]
    out: list[dict | None] = []
    for i in range(4):
        mates, table = sum(over) - over[i], facts["rate"].get(f"{i}|{champs[i]}")
        place = min(100, max(0, bisect_left(table, damage[i] / max(1, gold[i])))) if table else None
        out.append({"cs": cs[i], "usual": round(want[i]), "over": over[i], "mates": mates, "damage": place,
                    "kind": "cost" if over[i] >= OVER and mates <= -OVER else "extra" if over[i] >= OVER else "short" if over[i] <= -OVER else "usual"})
    return [*out, None]
