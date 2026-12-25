"""Download the stack's recent Ranked Flex games, with timelines, from Riot's API into data/stack/.

Needs two files that git ignores: riot_key.txt (your key from developer.riotgames.com) and stack.json (copy
stack.example.json). Only games where at least `min_together` of the listed players were on the same team are kept.

Run:  .venv/Scripts/python.exe -m flexreview.pull_stack [games]      (default 50)
"""

from __future__ import annotations

import gzip
import http.client
import json
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from flexreview import streak
from flexreview.paths import ROOT
from flexreview.timeline import compact, extras, read, save

OUT, FLEX, PAUSE_S = ROOT / "data" / "stack", 440, 1.25  # personal keys allow 100 calls per 2 minutes
AGENT = "Mozilla/5.0 (hobby script)"  # Riot's firewall blocks Python's default name with a 403
SAVED = 3  # raise when keep() stores something new; older saves are then refreshed
PAGES = 10  # hundreds of flex games to look back through for each player
POSITIONS = ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY")


_next: dict[str, float] = {}  # server -> when its next call may start. Riot counts each server separately
_lock = threading.Lock()


def riot(host: str, path: str, key: str, tries: int = 5, **query: object) -> object:
    """One call to Riot, paced to the key's limit for that server, also across threads. `tries` also covers a dropped connection."""
    url = f"https://{host}.api.riotgames.com{path}" + ("?" + urllib.parse.urlencode(query) if query else "")
    for _ in range(tries):
        with _lock:
            start = max(time.monotonic(), _next.get(host, 0.0))
            _next[host] = start + PAUSE_S
        time.sleep(max(0.0, start - time.monotonic()))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"X-Riot-Token": key, "User-Agent": AGENT, "Accept-Encoding": "gzip"}), timeout=30) as r:
                body = r.read()
                return json.loads(gzip.decompress(body) if r.headers.get("Content-Encoding") == "gzip" else body)
        except urllib.error.HTTPError as e:
            if e.code == 403 and b"error code" in e.read():
                raise SystemExit("Riot's firewall blocked the request before checking the key. The key may be fine.") from None
            if e.code in (401, 403):
                raise SystemExit("Riot refused the key. Development keys stop working after 24 hours: get a new one, "
                                 "put it in riot_key.txt and run this again.") from None
            if e.code == 404:
                return None
            if e.code != 429 and e.code < 500:
                raise
            wait = int(e.headers.get("Retry-After") or 10)
            if e.code == 429:
                with _lock:  # every thread waits, not only this one
                    _next[host] = max(_next[host], time.monotonic() + wait)
            else:
                time.sleep(wait)
        except (OSError, EOFError, http.client.HTTPException, json.JSONDecodeError):  # connection dropped or cut short
            time.sleep(20)
    raise SystemExit("Riot's API kept refusing; try again in a few minutes")


def player_order(parts: list[dict]) -> dict[int, int] | None:
    """Riot's participant id -> 1-10 (blue top, jungle, mid, bot, support, then red). None if roles are unclear."""
    order = {p["participantId"]: POSITIONS.index(p["teamPosition"]) + (1 if p["teamId"] == 100 else 6)
             for p in parts if p.get("teamPosition") in POSITIONS}
    return order if sorted(order.values()) == list(range(1, 11)) else None


def by_order(parts: list[dict], order: dict[int, int], value) -> list:
    return [value(p) for p in sorted(parts, key=lambda p: order[p["participantId"]])]


DAY = 86400


def end_stats(p: dict) -> dict:
    """What the timeline leaves out: vision, wards, damage and final CS."""
    return {"cs": p["totalMinionsKilled"] + p["neutralMinionsKilled"], "vision": p["visionScore"], "pinks": p.get("visionWardsBoughtInGame", 0),
            "damage": p["totalDamageDealtToChampions"]}


def keep(match: dict, puuids: dict[str, str], need: int) -> dict | None:
    """The stack's side of a usable game, or None (remakes, too few of us, unclear roles)."""
    info = match["info"]
    for team in (100, 200):
        ours = [p for p in info["participants"] if p["teamId"] == team]
        together = sum(p["puuid"] in puuids for p in ours)
        if together >= need:
            order = player_order(info["participants"])
            if info["gameDuration"] < 600 or order is None:
                return None
            return {"v": SAVED, "together": together, "blue": team == 100, "win": bool(ours[0]["win"]), "date": info["gameCreation"], "order": order,
                    "stats": by_order(info["participants"], order, end_stats),
                    "champs": by_order(info["participants"], order, lambda p: p["championName"]),
                    "roster": by_order(ours, order, lambda p: p["puuid"] in puuids),
                    # today's name for the roster, so a player who renamed keeps one history
                    "names": by_order(ours, order, lambda p: puuids[p["puuid"]].split("#")[0] if p["puuid"] in puuids else p.get("riotIdGameName") or "?"), "minutes": info["gameDuration"] / 60}
    return None


def champion_points(server: str, key: str, puuid: str, champion: int, tries: int = 5) -> int | None:
    """Lifetime mastery points on a champion, as they stand now. None if Riot has none: only asked right after a game on it, so that means missing, not 0."""
    m = riot(server, f"/lol/champion-mastery/v4/champion-masteries/by-puuid/{puuid}/by-champion/{champion}", key, tries=tries)
    return m["championPoints"] if m else None


def save_mastery(server: str, key: str, puuids: dict[str, str]) -> None:
    """Our own points on every champion today. Riot only shows them as they are now, so a later game needs a save from before it."""
    now = {name: {str(c["championId"]): c["championPoints"] for c in riot(server, f"/lol/champion-mastery/v4/champion-masteries/by-puuid/{p}", key) or []} for p, name in puuids.items()}
    out = ROOT / "data" / "mastery" / f"{int(time.time())}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(now), encoding="utf-8")


def add_draft(path: Path, match: dict, key: str) -> None:
    """All ten players' points on their champion, for a game under a day old. Points only: no ids or opponents' names."""
    parts, server = match["info"]["participants"], match["metadata"]["matchId"].split("_")[0].lower()
    order = player_order(parts)
    if order:
        points = by_order(parts, order, lambda p: [p["championId"], champion_points(server, key, p["puuid"], p["championId"]), p["summonerLevel"]])
        save(path, {**read(path), "draft": {"asked": time.time(), "players": points}})


def main() -> None:
    want = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    for f in ("riot_key.txt", "stack.json"):
        if not (ROOT / f).exists():
            raise SystemExit(f"{f} is missing. See README.md, 'Setup'.")
    key = (ROOT / "riot_key.txt").read_text(encoding="utf-8-sig").strip()
    cfg = json.loads((ROOT / "stack.json").read_text(encoding="utf-8-sig"))
    puuids = {}
    for name in cfg["players"]:
        user, _, tag = name.partition("#")
        a = riot(cfg["account_region"], f"/riot/account/v1/accounts/by-riot-id/{urllib.parse.quote(user)}/{urllib.parse.quote(tag)}", key)
        if not a:
            raise SystemExit(f"no Riot account called {name}")
        puuids[a["puuid"]] = name
    seen: dict[str, int] = {}
    for p in puuids:
        for start in range(0, PAGES * 100, 100):
            page = riot(cfg["match_region"], f"/lol/match/v5/matches/by-puuid/{p}/ids", key, queue=FLEX, count=100, start=start) or []
            for m in page:
                seen[m] = seen.get(m, 0) + 1
            if len(page) < 100:
                break
    need = cfg.get("min_together", 5)
    ids = sorted((m for m, n in seen.items() if n >= need), key=lambda m: int(m.split("_")[1]), reverse=True)
    print(f"{len(ids)} flex games with {need}+ of you in them")
    save_mastery(ids[0].split("_")[0].lower(), key, puuids) if ids else None
    got = 0
    for m in ids:
        if got == want:
            break
        path = OUT / f"{m}.json.gz"
        if not path.exists() or read(path)["info"].get("v") != SAVED:
            match = riot(cfg["match_region"], f"/lol/match/v5/matches/{m}", key)
            info = keep(match, puuids, need) if match else None
            if info and path.exists() and "kill_gold" in read(path):  # saved by an older version: the timeline is already here
                info.pop("order")
                save(path, {**read(path), "info": info})
                got += 1
                continue
            tl = riot(cfg["match_region"], f"/lol/match/v5/matches/{m}/timeline", key) if info else None
            if not tl:
                continue
            order = info.pop("order")
            save(path, {**compact(tl, order), **extras(tl, order), "info": info})
        got += 1
        saved = read(path)
        if "draft" not in saved and time.time() - saved["info"]["date"] / 1000 < DAY and (match := riot(cfg["match_region"], f"/lol/match/v5/matches/{m}", key)):
            add_draft(path, match, key)
    together = sorted((m for m, n in seen.items() if n >= streak.TOGETHER), key=lambda m: int(m.split("_")[1]), reverse=True)
    streak.update(together, set(puuids), lambda m: riot(cfg["match_region"], f"/lol/match/v5/matches/{m}", key))
    print(f"{got} games ready. Next: python -m flexreview.stack_report")


if __name__ == "__main__":
    main()
