"""Collects drafts only, from three regions at once: one call a game. Plan: docs/plans/draft.md, "More drafts".

Riot counts calls by region, so three regions go three times as fast, and the stack's own region stays free for the page's refresh.
Saved: patch, rank, champions, bans, damage by type, length and the result. Player ids are used to ask and are not saved with a game.

Run:  .venv/Scripts/python.exe -m flexreview.research.collect_more [games]     (default 100000; run again to resume)
      .venv/Scripts/python.exe -m flexreview.research.collect_more status
"""

from __future__ import annotations

import ctypes
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from flexreview.paths import ROOT
from flexreview.pull_stack import FLEX, riot
from flexreview.research.collect_ranked import TIERS, TOP, TRIES, Store, describe, ladder, patch_of, put

OUT = ROOT / "data" / "drafts"
PLACES = {"na1": "americas", "euw1": "europe", "kr": "asia"}  # the server players are listed on, and the region its matches are read from
RANKS = (*TIERS, "DIAMOND", *TOP)  # Gold to Challenger
DAYS, EACH, WORKERS, PART = 30, 10, 4, 500  # days back, games a player, players read at once in a region, games a file


def draft_of(match: dict, tier: str) -> dict | None:
    d = describe(match, tier)
    if d is None:
        return None
    bans = [[b["championId"] for b in t.get("bans", [])] for t in sorted(match["info"]["teams"], key=lambda t: t["teamId"])]
    return {**{k: d[k] for k in ("patch", "tier", "date", "minutes", "win", "champs", "dealt")}, "bans": bans}


def read_player(region: str, tier: str, who: str, key: str, newest: list[str], claim) -> tuple[list[str], list[dict]]:
    """A player's newest games: the ids that were read, and the drafts worth keeping."""
    ids = riot(region, f"/lol/match/v5/matches/by-puuid/{who}/ids", key, tries=TRIES, queue=FLEX, count=EACH, startTime=int(time.time()) - DAYS * 86400) or []
    read, games = [], []
    for m in filter(claim, ids):
        match = riot(region, f"/lol/match/v5/matches/{m}", key, tries=TRIES)
        read.append(m)
        if match and patch_of(match["info"]["gameVersion"]) not in newest:
            break  # newest first, so the rest are older still
        game = draft_of(match, tier) if match else None
        if game:
            games.append(game)
    return read, games


def collect(place: str, key: str, store: Store, newest: list[str], enough) -> None:
    """One region, until `enough()` says the aim is reached or a full round of players gives nothing new."""
    taken, lock, at_ladder = set(store.seen), threading.Lock(), -1

    def claim(m: str) -> bool:
        with lock:
            free = m not in taken
            taken.add(m)
            return free

    try:
        with ThreadPoolExecutor(WORKERS) as pool:
            while not enough():
                if not store.players:
                    if store.total == at_ladder:
                        print(f"{place}: a full round of players gave nothing new, so stopping", flush=True)
                        break
                    at_ladder = store.total
                    store.players = ladder(key, place, RANKS)
                    store.flush()
                some = [store.players.pop() for _ in range(min(WORKERS * 4, len(store.players)))]
                for read, games in pool.map(lambda x: read_player(PLACES[place], *x, key, newest, claim), some):
                    store.seen.update(read)
                    store.new += games
                if len(store.new) >= PART:
                    store.flush()
    finally:
        store.flush()


def main() -> None:
    key = (ROOT / "riot_key.txt").read_text(encoding="utf-8-sig").strip()
    stores = {p: Store(OUT / p, key) for p in PLACES}
    if sys.argv[1:] == ["status"]:
        print(f"{sum(s.saved for s in stores.values()):,} drafts saved: " + ", ".join(f"{p} {s.saved:,}" for p, s in stores.items()))
        return
    want = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    from flexreview.poster import Art  # only for Riot's public version list

    put(OUT / "versions.json", Art._get(f"{Art.BASE}/api/versions.json"))
    newest = list(dict.fromkeys(patch_of(v) for v in json.loads((OUT / "versions.json").read_text(encoding="utf-8"))))[:2]
    if sys.platform == "win32":  # keep the laptop awake while this runs; Windows forgets it when the program ends
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    total = lambda: sum(s.total for s in stores.values())
    began, had, stop = time.time(), total(), threading.Event()
    print(f"patches {newest}, {had:,} drafts so far, aiming for {want:,}", flush=True)
    threads = [threading.Thread(target=collect, args=(p, key, s, newest, lambda: stop.is_set() or total() >= want)) for p, s in stores.items()]
    for t in threads:
        t.start()
    try:
        while any(t.is_alive() for t in threads):
            for _ in range(600):
                if not any(t.is_alive() for t in threads):
                    break
                time.sleep(1)
            rate = max(1.0, (total() - had) / (time.time() - began) * 3600)
            print(f"{time.strftime('%d %b %H:%M')}  {total():,} of {want:,}, {rate:,.0f} an hour, about {max(0, want - total()) / rate:.1f} hours left", flush=True)
    finally:
        stop.set()  # Ctrl+C: each region finishes the players it is reading and saves
        for t in threads:
            t.join()
    print(f"done: {total():,} drafts in {OUT}")


if __name__ == "__main__":
    main()
