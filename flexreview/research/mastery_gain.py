"""How many mastery points does a win give, and a loss? Plan: docs/plans/draft.md.

Riot only shows points as they are after a game. If wins give more, the points hold a trace of the result, so the experience test has to take it off.
This looks at our own seven players every few minutes. When someone's points on a champion rise and exactly one game explains it, the rise and the result are kept,
without a name.

Run:  .venv/Scripts/python.exe -m flexreview.research.mastery_gain [hours]     watches (default 48 hours)
      .venv/Scripts/python.exe -m flexreview.research.mastery_gain show        what it has so far
"""

from __future__ import annotations

import json
import sys
import time
import urllib.parse

import numpy as np

from flexreview.paths import ROOT
from flexreview.pull_stack import riot

OUT = ROOT / "data" / "mastery_gains.jsonl"
RIFT = {400, 420, 430, 440, 490}  # five against five on Summoner's Rift; other modes give other amounts
EVERY, LATE, ENOUGH, TRIES = 900, 600, 15, 60  # seconds between looks, seconds Riot may lag, wins and losses needed


def measure(gains: list[dict]) -> dict | None:
    """Average points for a win and a loss, and the top of the 95% range of the difference. None until there are 15 of each."""
    win, loss = (np.array([g["gain"] for g in gains if g["queue"] in RIFT and g["win"] is w], dtype=float) for w in (True, False))
    if min(len(win), len(loss)) < ENOUGH:
        return None
    se = float((win.var(ddof=1) / len(win) + loss.var(ddof=1) / len(loss)) ** 0.5)
    return {"win": float(win.mean()), "loss": float(loss.mean()), "gap_high": float(win.mean() - loss.mean() + 1.96 * se), "wins": len(win), "losses": len(loss)}


def saved() -> list[dict]:
    return [json.loads(t) for t in OUT.read_text(encoding="utf-8").splitlines()] if OUT.exists() else []


def explain(matches: list[dict], puuid: str, champion: int, gain: int, since: float, until: float) -> dict | None:
    """The rise as one row, if exactly one game on that champion ended in the time between the two looks."""
    hits = []
    for m in matches:
        i = m["info"]
        me = next((p for p in i["participants"] if p["puuid"] == puuid), None)
        if me and me["championId"] == champion and since - LATE < i["gameCreation"] / 1000 + i["gameDuration"] <= until:
            hits.append({"gain": gain, "win": bool(me["win"]), "queue": i["queueId"], "minutes": round(i["gameDuration"] / 60, 1)})
    return hits[0] if len(hits) == 1 else None


def watch(hours: float) -> None:
    key = (ROOT / "riot_key.txt").read_text(encoding="utf-8-sig").strip()
    cfg = json.loads((ROOT / "stack.json").read_text(encoding="utf-8-sig"))
    ids = {n: riot(cfg["account_region"], "/riot/account/v1/accounts/by-riot-id/" + "/".join(urllib.parse.quote(x) for x in n.split("#")), key, tries=TRIES)["puuid"] for n in cfg["players"]}
    first = max((ROOT / "data" / "mastery").glob("*.json"), key=lambda f: int(f.stem))
    was = {n: (int(first.stem), {int(c): v for c, v in got.items()}) for n, got in json.loads(first.read_text(encoding="utf-8")).items() if n in ids}
    end = time.time() + 3600 * hours
    while time.time() < end:
        for n, who in ids.items():
            now = time.time()
            points = {c["championId"]: c["championPoints"] for c in riot("sg2", f"/lol/champion-mastery/v4/champion-masteries/by-puuid/{who}", key, tries=TRIES) or []}
            since, old = was.get(n, (now, points))
            rose = {c: v - old.get(c, 0) for c, v in points.items() if v > old.get(c, 0)}
            if rose:
                found = riot(cfg["match_region"], f"/lol/match/v5/matches/by-puuid/{who}/ids", key, tries=TRIES, count=30, startTime=int(since) - 7200) or []
                matches = [m for i in found if (m := riot(cfg["match_region"], f"/lol/match/v5/matches/{i}", key, tries=TRIES))]
                rows = [r for c, v in rose.items() if (r := explain(matches, who, c, v, since, now))]
                with OUT.open("a", encoding="utf-8") as f:
                    f.writelines(json.dumps(r) + "\n" for r in rows)
                print(f"{time.strftime('%d %b %H:%M')}  {len(rose)} rose, {len(rows)} explained by one game, {len(saved())} saved", flush=True)
            was[n] = (now, points)
        time.sleep(EVERY)


def main() -> None:
    if sys.argv[1:] == ["show"]:
        print(f"{len(saved())} saved:", measure(saved()) or f"needs {ENOUGH} wins and {ENOUGH} losses on Summoner's Rift")
        return
    watch(float(sys.argv[1]) if len(sys.argv) > 1 else 48)


if __name__ == "__main__":
    main()
