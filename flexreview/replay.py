"""One game as moving points: where all ten players were each minute, every death, and what was taken. Our five always come first."""

from __future__ import annotations

from flexreview.moments import NAMES


def place(x: float | None, y: float | None) -> list[int | None]:
    """A place in thousandths of the map from the top left."""
    return [None, None] if x is None or y is None else [max(0, min(1000, round(1000 * x / 14870))), max(0, min(1000, round(1000 - 1000 * y / 14980)))]


def replay(g: dict, us: int, seconds: float) -> dict:
    """Places are in thousandths of the map from the top left. People are 0 to 4 for us and 5 to 9 for them."""
    order, mine = [*range(us, us + 5), *range(5 - us, 10 - us)], 100 if us == 0 else 200
    seat = {p + 1: n for n, p in enumerate(order)}
    took = [[round(t), int(team == mine), NAMES[kind]] for t, team, kind in g["monsters"] if kind in NAMES] + [[round(t[0]), int(t[1] == mine), "a tower"] for t in g["towers"]]
    return {"end": max(round(seconds), 60 * (len(g["frames"]) - 2) + 1), "at": [[v for i in order for v in place(*f[i][:2])] for f in g["frames"]],
            "kills": [[round(k[0]), seat.get(k[1], -1), seat[k[2]], *place(k[4], k[5])] for k in g["kills"] if k[2] in seat], "took": sorted(took)}
