"""Where pro teams stand before dragon and Baron, counted by the same code as the stack's games.

Run:  .venv/Scripts/python.exe -m flexreview.research.pro_setup      writes reports/results/pro_setup.json
"""

from __future__ import annotations

import json

from flexreview.paths import ROOT
from flexreview.patterns import by_kind, setups
from flexreview.timeline import read


def main() -> None:
    index = json.loads((ROOT / "data" / "pro_index.json").read_text(encoding="utf-8"))
    files = [f for i in dict.fromkeys(r["id"] for r in index if r["winner"] in ("1", "2")) if (f := ROOT / "data" / "pro" / f"{i}.json.gz").exists()]
    found = [o for f in files for g in [read(f)] for us in (0, 5) for o in setups(g, us)]  # one game in memory at a time
    out = {"games": len(files), **by_kind(found)}
    (ROOT / "reports" / "results" / "pro_setup.json").write_text(json.dumps(out) + "\n", encoding="utf-8")
    print(len(files), {k: {a: b for a, b in v.items() if a != "map"} for k, v in out.items() if k != "games"})


if __name__ == "__main__":
    main()
