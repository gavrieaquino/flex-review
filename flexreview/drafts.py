"""Our drafts across all games: how often each problem that passed its test happens to us, next to teams near our rank.

The rule was written before the counts were seen: docs/plans/draft.md, "Our drafts across all games".
"""

from __future__ import annotations

from math import comb, exp

LUCK = 0.05 / 3
NAMES = {"Role": ("role", "Someone outside their champion's usual roles"), "Damage mix": ("damage mix", "Nearly all one damage type"), "Front line": ("front line", "No tank")}


def tail(k: int, n: int, p: float) -> tuple[float, float]:
    """The chance of k or more, and of k or fewer, when each of n happens with chance p."""
    each = [comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(n + 1)]
    return sum(each[k:]), sum(each[: k + 1])


def judge(k: int, n: int, p: float) -> int:
    """-1 when it happens to us clearly more often than usual, 1 when clearly less, otherwise 0."""
    more, fewer = tail(k, n, p)
    return -1 if more < LUCK else 1 if fewer < LUCK else 0


def data(pages: list[dict], checks: dict, few: int) -> dict | None:
    """`pages` is what the page shows for each game, oldest first. `checks` holds each check's weight and usual rate."""
    rows = []
    for label, (key, title) in NAMES.items():
        seen = [(g["id"], c["good"]) for g in pages for c in g["draft"]["checks"] if c["label"] == label]
        if key not in checks or not seen:
            continue
        bad, usual = [i for i, good in seen if not good], checks[key]["often"]
        rows.append({"title": title, "count": len(bad), "games": len(seen), "share": round(100 * len(bad) / len(seen)), "usual": round(100 * usual), "way": judge(len(bad), len(seen), usual),
                     "points": round(100 * (0.5 - 1 / (1 + exp(-checks[key]["weight"]))), 1), "extra": (len(bad) / len(seen) - usual) * -checks[key]["weight"], "latest": bad[-3:][::-1]})
    if not rows:
        return None
    rows.sort(key=lambda r: -r.pop("extra"))  # what costs us the most beyond the usual comes first
    known = [[o["mastery"] for o in g["draft"]["ours"] if o["mastery"] is not None] for g in pages]
    return {"checks": rows, "new": {"count": sum(min(x) < few for x in known if x), "games": sum(bool(x) for x in known), "under": few}}
