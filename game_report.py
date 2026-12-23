"""One game, two pictures: the full review and a poster of the one moment to watch. Pro games are the yardstick.

    game_report.py                      your newest flex game
    game_report.py SG2_123456           one of your games
    game_report.py --pro ID "Gen.G"     a pro game from that team's side (a demo)

Writes to reports/private/ (your games) or reports/sample/ (pro games): NAME.png and NAME.pdf (review), NAME_poster.png.
moments.py decides what mattered and how it is judged; poster.py draws it.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from measure import measure, win_chance
from moments import describe, moments, pick
from poster import Art, poster, review
from timeline import ROLES, read

HERE = Path(__file__).resolve().parent
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
QUIET = ("--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", "--disable-sync", "--disable-background-networking",
         "--disable-component-update")


def prepare(g: dict, info: dict, bench: dict, pro_map: dict, art: Art) -> dict:
    """Everything the pictures need, worked out once."""
    blue = info["blue"]
    champs, m, wc = [art.name(c) for c in info["champs"]], measure(g, blue), win_chance(g, blue, bench["model"])
    swings = pick([describe(g, x, blue, champs, pro_map, m["objectives"]) for x in moments(g, wc)])
    return {"g": g, "info": info, "champs": champs, "m": m, "wc": wc, "swings": swings, "us": 0 if blue else 5}


def render(text: str, out: Path, pdf: bool) -> None:
    """A picture cut to the height of its content, and the same page as a PDF if asked."""
    out.parent.mkdir(parents=True, exist_ok=True)
    began = time.time() - 1
    width = int(re.search(r"body\{width:(\d+)px", text)[1])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        src = Path(t) / "page.html"

        def edge(*flags: str) -> str:
            for attempt in range(4):  # Edge sometimes stalls on start when memory is short
                p = subprocess.Popen([str(EDGE), *QUIET, f"--user-data-dir={t}/profile{attempt}", *flags, src.as_uri()],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                try:
                    return p.communicate(timeout=20)[0].decode("utf-8", "replace")
                except subprocess.TimeoutExpired:  # stop this Edge and the helpers it started, nothing else
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], check=False, capture_output=True)
                    p.communicate()
            raise SystemExit("Edge did not respond; close some programs and run this again")

        src.write_text(text.replace("</body>", "<script>document.title='H'+Math.ceil(document.body.getBoundingClientRect().height)</script></body>"), encoding="utf-8")
        found = re.search(r"<title>H(\d+)</title>", edge("--dump-dom", f"--window-size={width},2000"))
        if not found:
            raise SystemExit("could not measure the page")
        height = int(found[1])
        src.write_text(text.replace("</style>", f"@page{{size:{width}px {height + 1}px;margin:0}}</style>", 1), encoding="utf-8")
        edge(f"--screenshot={out}", f"--window-size={width},{height}", "--force-device-scale-factor=2", "--hide-scrollbars")
        if pdf:
            edge(f"--print-to-pdf={out.with_suffix('.pdf')}", "--no-pdf-header-footer")
    if not out.exists() or out.stat().st_mtime < began:
        raise SystemExit(f"Edge did not write {out.name}; run this again")
    print(f"wrote {out}{' and .pdf' if pdf else ''}")


def pro_game(gid: str, team: str) -> tuple[dict, dict]:
    import polars as pl

    from pro_levers import RAW

    row = next(r for r in json.loads((HERE / "data" / "pro_index.json").read_text(encoding="utf-8")) if r["id"] == gid)
    d = pl.read_csv(RAW / "2026_LoL_esports_match_data_from_OraclesElixir.csv", columns=["gameid", "side", "position", "playername", "champion"],
                    infer_schema_length=0).filter((pl.col("gameid") == gid) & (pl.col("position") != "team"))
    at = {(s, p): (n, c) for s, p, n, c in d.select("side", "position", "playername", "champion").iter_rows()}
    ten = [at[s, p] for s in ("Blue", "Red") for p in ROLES]
    blue = row["blue"] == team
    other = row["red"] if blue else row["blue"]
    return read(HERE / "data" / "pro" / f"{gid}.json.gz"), {
        "blue": blue, "win": (row["winner"] == "1") == blue, "champs": [c for _, c in ten], "names": [n for n, _ in ten[0 if blue else 5:][:5]],
        "minutes": float(row["minutes"]), "against": f" against {other}", "when": f"{team}, {int(row['date'][8:10])} {dt.date.fromisoformat(row['date'][:10]):%B %Y}", "title": f"{team} against {other}"}


def stack_game(gid: str | None) -> tuple[dict, dict, str]:
    files = sorted((HERE / "data" / "stack").glob("*.json.gz"), key=lambda p: int(p.name.split(".")[0].split("_")[1]))
    if not files:
        raise SystemExit("no games yet; run pull_stack.py first")
    path = HERE / "data" / "stack" / f"{gid}.json.gz" if gid else files[-1]
    g = read(path)
    when = dt.datetime.fromtimestamp(g["info"]["date"] / 1000)
    return g, {**g["info"], "against": "", "when": f"{when.day} {when:%B %Y}", "title": "Flex game review"}, path.name.split(".")[0]


def main() -> None:
    bench, pro_map, levers = (json.loads((HERE / "reports" / f).read_text(encoding="utf-8")) for f in ("pro_benchmarks.json", "pro_map.json", "pro_levers.json"))
    if sys.argv[1:2] == ["--pro"]:
        gid = sys.argv[2]
        g, info = pro_game(gid, sys.argv[3])
        folder = HERE / "reports" / "sample"
    else:
        g, info, gid = stack_game(sys.argv[1] if len(sys.argv) > 1 else None)
        folder = HERE / "reports" / "private"
    art = Art()
    d = prepare(g, info, bench, pro_map, art)
    render(review(d, bench, pro_map, levers, art), folder / f"{gid}.png", pdf=True)
    small = poster(d, art)
    if small:
        render(small, folder / f"{gid}_poster.png", pdf=False)


if __name__ == "__main__":
    main()
