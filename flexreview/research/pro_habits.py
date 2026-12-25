"""How pro teams throw leads and where pros die, counted by the same code as the stack's games.

Run:  .venv/Scripts/python.exe -m flexreview.research.pro_habits      writes reports/results/pro_habits.json
"""

from __future__ import annotations

import json

from flexreview.deaths import deaths, summary
from flexreview.measure import win_chance
from flexreview.paths import ROOT
from flexreview.throws import STARTS, count
from flexreview.timeline import read


def main() -> None:
    index = json.loads((ROOT / "data" / "pro_index.json").read_text(encoding="utf-8"))
    model = json.loads((ROOT / "reports" / "results" / "pro_benchmarks.json").read_text(encoding="utf-8"))["model"]
    winners = {r["id"]: r["winner"] for r in index if r["winner"] in ("1", "2")}
    total, died, games = {"leads": 0, "held": 0, "starts": dict.fromkeys(STARTS, 0)}, [], 0
    for i, winner in winners.items():  # one game in memory at a time
        f = ROOT / "data" / "pro" / f"{i}.json.gz"
        if not f.exists():
            continue
        g, games = read(f), games + 1
        got = count([(g, us, win_chance(g, us == 0, model), (winner == "1") == (us == 0)) for us in (0, 5)])
        total = {"leads": total["leads"] + got["leads"], "held": total["held"] + got["held"], "starts": {k: total["starts"][k] + got["starts"][k] for k in STARTS}}
        died += [x for us in (0, 5) for x in deaths(g, us)]
    out = {"games": games, "throws": total, "deaths": summary(died)}
    (ROOT / "reports" / "results" / "pro_habits.json").write_text(json.dumps(out) + "\n", encoding="utf-8")
    print(games, total)


if __name__ == "__main__":
    main()
