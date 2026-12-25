"""One game: a full review (PDF, landscape pages) and a poster of the one moment to watch. Pro games are the yardstick.

    python -m flexreview.game_report                      your newest flex game
    python -m flexreview.game_report SG2_123456           one of your games
    python -m flexreview.game_report --pro ID "Gen.G"     a pro game from that team's side (a demo)

Writes to reports/private/ (your games) or reports/sample/ (pro games): NAME.pdf (review) and NAME_poster.png.
moments.py decides what mattered and how it is judged; poster.py draws it.
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from flexreview.measure import measure, win_chance
from flexreview.moments import describe, last_fight, moments, name_last, pick
from flexreview.paths import ROOT
from flexreview.players import breakdown, history
from flexreview.poster import Art, H, W, poster, review
from flexreview.timeline import ROLES, read

EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
QUIET = ("--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", "--disable-sync", "--disable-background-networking",
         "--disable-component-update")


def prepare(g: dict, info: dict, bench: dict, pro_map: dict, art: Art, past: list) -> dict:
    """Everything the pictures need, worked out once."""
    blue = info["blue"]
    champs, m, wc = [art.name(c) for c in info["champs"]], measure(g, blue), win_chance(g, blue, bench["model"])
    found, end = moments(g, wc), last_fight({**g, "info": info}, wc, blue, info["win"])
    if end:
        found = [x for x in found if x["to"] <= end["from"]]
    swings = pick([describe(g, x, blue, champs, pro_map, m["objectives"]) for x in found], 4 if end else 5)
    if end:
        swings.append(name_last(describe(g, end, blue, champs, pro_map, m["objectives"]), {**g, "info": info}, blue))
        wc = [*wc[:-1], end["after"]]  # the chart ends where the game did
    d = {"g": g, "info": info, "champs": champs, "m": m, "wc": wc, "swings": swings, "us": 0 if blue else 5}
    return {**d, "players": breakdown(d, past, bench["players"])}


def edge(text: str, out: Path, *flags: str) -> None:
    """Draw a page with Edge. It sometimes stalls on start when memory is short, so it gets a few tries."""
    out.parent.mkdir(parents=True, exist_ok=True)
    began = time.time() - 1
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        src = Path(t) / "page.html"
        src.write_text(text, encoding="utf-8")
        for attempt in range(4):
            p = subprocess.Popen([str(EDGE), *QUIET, f"--user-data-dir={t}/profile{attempt}", *flags, src.as_uri()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                p.wait(timeout=20)
                break
            except subprocess.TimeoutExpired:  # stop this Edge and the helpers it started, nothing else
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], check=False, capture_output=True)
                p.wait()
        else:
            raise SystemExit("Edge did not respond; close some programs and run this again")
    if not out.exists() or out.stat().st_mtime < began:
        raise SystemExit(f"Edge did not write {out.name}. Close it if it is open, then run this again.")
    print(f"wrote {out}")


def save_pdf(text: str, out: Path) -> None:
    edge(text, out, f"--print-to-pdf={out}", "--no-pdf-header-footer")


def save_png(text: str, out: Path, width: int, height: int) -> None:
    edge(text, out, f"--screenshot={out}", f"--window-size={width},{height}", "--force-device-scale-factor=2", "--hide-scrollbars")


def pro_game(gid: str, team: str) -> tuple[dict, dict]:
    import polars as pl

    from flexreview.research.pro_levers import RAW

    row = next(r for r in json.loads((ROOT / "data" / "pro_index.json").read_text(encoding="utf-8")) if r["id"] == gid)
    ends = ("total cs", "visionscore", "controlwardsbought", "damagetochampions")
    d = pl.read_csv(RAW / "2026_LoL_esports_match_data_from_OraclesElixir.csv", columns=["gameid", "side", "position", "playername", "champion", *ends],
                    infer_schema_length=0).filter((pl.col("gameid") == gid) & (pl.col("position") != "team"))
    at = {(s, p): (n, c) for s, p, n, c in d.select("side", "position", "playername", "champion").iter_rows()}
    num = {(x["side"], x["position"]): {k: float(x[c] or 0) for k, c in zip(("cs", "vision", "pinks", "damage"), ends)} for x in d.iter_rows(named=True)}
    ten = [at[s, p] for s in ("Blue", "Red") for p in ROLES]
    blue = row["blue"] == team
    other = row["red"] if blue else row["blue"]
    return read(ROOT / "data" / "pro" / f"{gid}.json.gz"), {
        "stats": [num[s, p] for s in ("Blue", "Red") for p in ROLES], "blue": blue, "win": (row["winner"] == "1") == blue, "champs": [c for _, c in ten], "names": [n for n, _ in ten[0 if blue else 5:][:5]],
        "minutes": float(row["minutes"]), "against": f" against {other}", "when": f"{team}, {int(row['date'][8:10])} {dt.date.fromisoformat(row['date'][:10]):%B %Y}", "title": f"{team} against {other}"}


def stack_game(gid: str | None) -> tuple[dict, dict, str]:
    files = sorted((ROOT / "data" / "stack").glob("*.json.gz"), key=lambda p: int(p.name.split(".")[0].split("_")[1]))
    if not files:
        raise SystemExit("no games yet; run python -m flexreview.pull_stack first")
    path = ROOT / "data" / "stack" / f"{gid}.json.gz" if gid else files[-1]
    g = read(path)
    when = dt.datetime.fromtimestamp(g["info"]["date"] / 1000)
    return g, {**g["info"], "against": "", "when": f"{when.day} {when:%B %Y}", "title": "Flex game review"}, path.name.split(".")[0]


def main() -> None:
    bench, pro_map, levers = (json.loads((ROOT / "reports" / "results" / f).read_text(encoding="utf-8")) for f in ("pro_benchmarks.json", "pro_map.json", "pro_levers.json"))
    if sys.argv[1:2] == ["--pro"]:
        gid = sys.argv[2]
        g, info = pro_game(gid, sys.argv[3])
        folder, past = ROOT / "reports" / "sample", []
    else:
        g, info, gid = stack_game(sys.argv[1] if len(sys.argv) > 1 else None)
        folder, past = ROOT / "reports" / "private", history(ROOT / "data" / "stack", gid)
    art = Art()
    d = prepare(g, info, bench, pro_map, art, past)
    save_pdf(review(d, bench, pro_map, levers, art), folder / f"{gid}.pdf")
    small = poster(d, art)
    if small:
        save_png(small, folder / f"{gid}_poster.png", W, H)


if __name__ == "__main__":
    main()
