"""Download pro timelines from Leaguepedia (CC BY-SA wiki; data originally Riot's) into data/pro/. Resumes if stopped.

Major leagues that publish timelines, 2026 season. The LPL publishes none. One request at a time, with a pause.

Run:  .venv/Scripts/python.exe -m flexreview.research.fetch_pro
"""

from __future__ import annotations

import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from flexreview.paths import ROOT
from flexreview.timeline import compact, save

OUT = ROOT / "data" / "pro"
API = "https://lol.fandom.com/api.php"
LEAGUES = ("LoL Champions Korea", "LoL EMEA Championship", "League of Legends Championship Pacific",
           "Circuit Brazilian League of Legends", "League of Legends Championship Series")
SINCE, BATCH, PAUSE_S = "2026-01-01", 6, 1.0


def call(**params: str) -> dict:
    url = API + "?" + urllib.parse.urlencode({"format": "json", "formatversion": "2", **params})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (hobby research script)", "Accept-Encoding": "gzip"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
                d = json.loads(gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw)
            if "error" not in d:
                return d
            why = d["error"].get("code")
        except (urllib.error.URLError, TimeoutError) as e:
            why = str(e)
        print("retrying:", why, flush=True)
        time.sleep(15 * (attempt + 1))
    raise SystemExit("Leaguepedia kept refusing; run again later (finished games are kept)")


def index() -> list[dict]:
    rows: list[dict] = []
    names = ",".join(f"'{x}'" for x in LEAGUES)
    while True:
        d = call(action="cargoquery", limit="500", offset=str(len(rows)),
                 tables="ScoreboardGames=G,PostgameJsonMetadata=P,Tournaments=T",
                 join_on="G.RiotPlatformGameId=P.RiotPlatformGameId,G.OverviewPage=T.OverviewPage",
                 fields="G.RiotPlatformGameId=id,P.TimelinePage=page,T.League=league,G.DateTime_UTC=date,G.Team1=blue,"
                        "G.Team2=red,G.Winner=winner,G.Patch=patch,G.Gamelength_Number=minutes",
                 where=f"P.TimelinePage IS NOT NULL AND G.DateTime_UTC>='{SINCE}' AND T.League IN ({names})",
                 order_by="G.DateTime_UTC,G.RiotPlatformGameId")
        got = [r["title"] for r in d["cargoquery"]]
        rows += got
        if len(got) < 500:
            return rows
        time.sleep(PAUSE_S)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = index()
    (ROOT / "data" / "pro_index.json").write_text(json.dumps(rows), encoding="utf-8")
    todo = [r for r in rows if not (OUT / f"{r['id']}.json.gz").exists()]
    print(f"{len(rows)} games listed, {len(todo)} to fetch", flush=True)
    for i in range(0, len(todo), BATCH):
        part = {r["page"]: r["id"] for r in todo[i:i + BATCH]}
        more: dict = {}
        while True:  # large replies come in pieces
            d = call(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(part), **more)
            for p in d["query"]["pages"]:
                if "revisions" in p:
                    try:
                        save(OUT / f"{part[p['title']]}.json.gz", compact(json.loads(p["revisions"][0]["slots"]["main"]["content"])))
                    except (KeyError, ValueError, TypeError, IndexError) as e:
                        print("skipped", p["title"], repr(e), flush=True)
            if "continue" not in d:
                break
            more = d["continue"]
        if i // BATCH % 20 == 0:
            print(f"{i + len(part)} of {len(todo)}", flush=True)
        time.sleep(PAUSE_S)
    print("done", len(list(OUT.glob("*.gz"))), flush=True)


if __name__ == "__main__":
    main()
