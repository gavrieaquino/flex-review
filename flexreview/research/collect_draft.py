"""Collects drafts with how well all ten players knew their champion, for the draft win chance. Plan: docs/plans/draft.md.

Riot only shows mastery as it is now, so only games that ended in the last day are used, and asked about right away. A game is
kept as champions, points, account levels and the result. Player ids are used to ask and are not saved with a game.

Run:  .venv/Scripts/python.exe -m flexreview.research.collect_draft [games]     (default 4000; run again to resume)
      .venv/Scripts/python.exe -m flexreview.research.collect_draft status
"""

from __future__ import annotations

import ctypes
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from flexreview.paths import ROOT
from flexreview.pull_stack import FLEX, by_order, champion_points, riot
from flexreview.research.collect_ranked import PART, PLATFORM, REGION, TRIES, Store, describe, ladder

OUT = ROOT / "data" / "draft"
DAY, EACH, STEPS, WORKERS = 86400, 2, 3, 16  # seconds; games per player; how far to follow teammates and opponents; players read at once


def draft_of(match: dict, tier: str, key: str) -> dict | None:
    """One draft with everyone's points on their champion, or None for a game that can't be used."""
    info = match["info"]
    if time.time() - (info["gameCreation"] / 1000 + info["gameDuration"]) > DAY:
        return None
    d = describe(match, tier)
    if d is None:
        return None
    parts, order = info["participants"], d["order"]
    d["players"] = by_order(parts, order, lambda p: [champion_points(PLATFORM, key, p["puuid"], p["championId"], TRIES), p["summonerLevel"]])
    if any(points is None for points, _ in d["players"]):
        return None
    d["asked"] = time.time()
    return {k: d[k] for k in ("patch", "tier", "date", "minutes", "win", "champs", "players", "asked")}


def read_player(tier: str, who: str, key: str, claim) -> list[tuple[str, dict | None, list[str]]]:
    """A player's newest games: id, the draft or None, and who else played. `claim` says whether a game is still free to read."""
    ids = riot(REGION, f"/lol/match/v5/matches/by-puuid/{who}/ids", key, tries=TRIES, queue=FLEX, count=EACH, startTime=int(time.time()) - DAY) or []
    out = []
    for m in filter(claim, ids):
        match = riot(REGION, f"/lol/match/v5/matches/{m}", key, tries=TRIES)
        game = draft_of(match, tier, key) if match else None
        out.append((m, game, [p["puuid"] for p in match["info"]["participants"] if p["puuid"] != who] if game else []))
    return out


def collect(want: int, key: str, store: Store) -> None:
    taken = store.seen | {f.name.split(".")[0] for f in (ROOT / "data" / "stack").glob("*.gz")}
    lock, asked = threading.Lock(), set()

    def claim(m: str) -> bool:
        with lock:
            free = m not in taken
            taken.add(m)
            return free

    began, had, empty = time.time(), store.total, 0
    print(f"{store.total} drafts so far, aiming for {want}", flush=True)
    pool, busy = ThreadPoolExecutor(WORKERS), {}
    try:
        while store.total < want:
            if not store.players and not busy:
                empty += 1
                if empty > 6:  # everyone listed has been asked about today, several times over
                    print("stopping early: nobody new has played", flush=True)
                    break
                asked.clear()
                store.players = ladder(key)
                store.flush()
            while store.players and len(busy) < WORKERS:
                tier, who = store.players.pop()
                if who in asked:
                    continue
                asked.add(who)
                busy[pool.submit(read_player, tier, who, key, claim)] = tier
            for f in wait(busy, return_when=FIRST_COMPLETED).done if busy else ():
                tier = busy.pop(f)
                for m, game, others in f.result():
                    if store.total >= want:
                        break
                    store.seen.add(m)
                    if not game:
                        continue
                    empty = 0
                    store.new.append(game)
                    if tier.count("~") < STEPS:  # the others in this game are active today, so ask about them next. Each ~ is one step from the ranked list
                        store.players += [[tier + "~", p] for p in others]
                    if len(store.new) >= PART:
                        store.flush()
                        rate = (store.total - had) / (time.time() - began) * 3600
                        print(f"{time.strftime('%d %b %H:%M')}  {store.total} of {want}, {rate:,.0f} an hour, about {(want - store.total) / rate:.1f} hours left, patch {game['patch']}", flush=True)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    store.players = []
    store.flush()
    print(f"done: {store.total} drafts in {store.dir}")


def main() -> None:
    key = (ROOT / "riot_key.txt").read_text(encoding="utf-8-sig").strip()
    store = Store(OUT, key)
    if sys.argv[1:] == ["status"]:
        print(f"{store.saved} drafts saved")
        return
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    try:
        collect(int(sys.argv[1]) if len(sys.argv) > 1 else 4000, key, store)
    finally:
        store.flush()


if __name__ == "__main__":
    main()
