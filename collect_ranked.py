"""Collect Ranked Flex games from Gold, Platinum and Emerald for the champion and item tests (docs/PLAN_loop_and_champions.md).

Lists players by rank on the stack's server, reads up to eight recent games each, and keeps only games on the two newest
patches. Saved: patch, rank, champions, items and when they were bought, gold, XP and CS each minute, kills, towers,
objectives and the result. Never saved with a game: names or player ids. The list of players still to read sits in
data/ranked/state.json while collecting and is removed when the target is reached. Everything stays in data/, which git ignores.

Run:  .venv/Scripts/python.exe collect_ranked.py [games]     (default 20000, about 18 hours; run again to resume)
      .venv/Scripts/python.exe collect_ranked.py status
"""

from __future__ import annotations

import ctypes
import gzip
import hashlib
import json
import random
import sys
import time
from pathlib import Path

from pull_stack import FLEX, by_order, player_order, riot
from timeline import compact

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "ranked"
PLATFORM, REGION, DAYS = "sg2", "sea", 30
TIERS, DIVISIONS = ("GOLD", "PLATINUM", "EMERALD"), ("I", "II", "III", "IV")
PAGES, EACH, PART, TRIES = 4, 8, 50, 60  # ladder pages per division, games per player, games per file, retries (rides out an outage)


def patch_of(version: str) -> str:
    return ".".join(version.split(".")[:2])


def bought(tl: dict, order: dict[int, int]) -> list[list]:
    """[second, player 1-10, what, item, item it turned into]: B bought, S sold, D used up or built into something, U undone."""
    kinds = {"ITEM_PURCHASED": "B", "ITEM_SOLD": "S", "ITEM_DESTROYED": "D", "ITEM_UNDO": "U"}
    return [[round(e["timestamp"] / 1000), order[e["participantId"]], kinds[e["type"]], e.get("itemId", e.get("beforeId", 0)), e.get("afterId", 0)]
            for f in tl["info"]["frames"] for e in f["events"] if e["type"] in kinds and e.get("participantId") in order]


def describe(match: dict, tier: str) -> dict | None:
    """What is kept from a match, or None for remakes and games with unclear roles."""
    info = match["info"]
    order = player_order(info["participants"])
    if info.get("queueId") != FLEX or info["gameDuration"] < 600 or order is None:
        return None
    ps = info["participants"]
    return {"patch": patch_of(info["gameVersion"]), "tier": tier, "date": info["gameCreation"], "minutes": round(info["gameDuration"] / 60, 1),
            "win": next(bool(p["win"]) for p in ps if p["teamId"] == 100), "order": order,
            "champs": by_order(ps, order, lambda p: p["championName"]), "items": by_order(ps, order, lambda p: [p[f"item{i}"] for i in range(7)]),
            "dealt": by_order(ps, order, lambda p: [p[k] for k in ("physicalDamageDealtToChampions", "magicDamageDealtToChampions", "trueDamageDealtToChampions", "totalHeal")])}


def extras(tl: dict, order: dict[int, int]) -> dict:
    """What pricing a play needs on top: inhibitors [sec, team that took it] and the gold for each kill [sec, victim, bounty, shutdown]."""
    inhibitors, gold = [], []
    for e in (e for f in tl["info"]["frames"] for e in f["events"]):
        t = e["timestamp"] / 1000
        if e["type"] == "BUILDING_KILL" and e.get("buildingType") == "INHIBITOR_BUILDING":
            inhibitors.append([t, 100 if e["teamId"] == 200 else 200])
        elif e["type"] == "CHAMPION_KILL":
            gold.append([t, order.get(e["victimId"], 0), e.get("bounty", 0), e.get("shutdownBounty", 0)])
    return {"inhibitors": inhibitors, "kill_gold": gold}


def slim(match: dict, tl: dict, tier: str) -> dict | None:
    d = describe(match, tier)
    if d is None:
        return None
    order = d.pop("order")
    g = compact(tl, order)
    return {"info": d, **g, "buys": bought(tl, order), **extras(tl, order)}


def load_all(folder: Path = OUT) -> list[dict]:
    return [json.loads(x) for f in sorted(folder.glob("part_*.jsonl.gz")) for x in gzip.decompress(f.read_bytes()).decode().splitlines()]


def put(path: Path, data: bytes) -> None:
    """Write beside the file, then swap, so a stop halfway never leaves a broken file."""
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


class Store:
    """Finished games in files of 50, and where the run is up to."""

    def __init__(self, folder: Path, key: str = "") -> None:
        self.dir, self.state, self.new = folder, folder / "state.json", []
        folder.mkdir(parents=True, exist_ok=True)
        s = json.loads(self.state.read_text(encoding="utf-8")) if self.state.exists() else {}
        self.players, self.seen, self.saved, self.parts = s.get("players", []), set(s.get("seen", [])), s.get("saved", 0), s.get("parts", 0)
        # Riot's player ids only work with the key that fetched them, so a new key needs a new list. Games are kept.
        self.key = hashlib.sha256(key.encode()).hexdigest()[:12]
        if s.get("key") != self.key:
            self.players = []

    @property
    def total(self) -> int:
        return self.saved + len(self.new)

    def flush(self) -> None:
        if self.new:
            self.parts += 1  # state is written second: after a crash in between, the same part number is simply written again
            put(self.dir / f"part_{self.parts:05d}.jsonl.gz", gzip.compress("\n".join(json.dumps(g, separators=(",", ":")) for g in self.new).encode()))
            self.saved += len(self.new)
            self.new = []
        put(self.state, json.dumps({"players": self.players, "seen": sorted(self.seen), "saved": self.saved, "parts": self.parts, "key": self.key}).encode())


def ladder(key: str) -> list[list[str]]:
    """Players from random pages of every division, mixed so each rank is read evenly."""
    by_tier: dict[str, list] = {t: [] for t in TIERS}
    for tier in TIERS:
        for div in DIVISIONS:
            top = 16
            for _ in range(PAGES):
                page = random.randint(1, top)
                found = riot(PLATFORM, f"/lol/league/v4/entries/RANKED_FLEX_SR/{tier}/{div}", key, tries=TRIES, page=page) or []
                if not found:
                    top = max(1, page // 2)
                by_tier[tier] += [p["puuid"] for p in found if not p.get("inactive")]
        by_tier[tier] = random.sample(sorted(set(by_tier[tier])), len(set(by_tier[tier])))
    mixed = [[t, by_tier[t][i]] for i in range(max(map(len, by_tier.values()))) for t in TIERS if i < len(by_tier[t])]
    return mixed[::-1]  # read from the end, so a finished player can be popped


def collect(want: int, key: str, store: Store) -> None:
    versions = [patch_of(v) for v in json.loads((HERE / "data" / "ranked" / "versions.json").read_text(encoding="utf-8"))]
    newest = list(dict.fromkeys(versions))[:2]
    ours = {f.name.split(".")[0] for f in (HERE / "data" / "stack").glob("*.gz")}  # the stack's own games are what we want to explain
    began, had, at_ladder = time.time(), store.total, -1
    print(f"patches {newest}, {store.total} games so far, aiming for {want}", flush=True)
    while store.total < want:
        if not store.players:
            if store.total == at_ladder:
                print("a full round of players gave nothing new, so stopping early", flush=True)
                break
            at_ladder = store.total
            store.players = ladder(key)
            print(f"{len(store.players)} players to read", flush=True)
            store.flush()
        tier, who = store.players[-1]
        ids = riot(REGION, f"/lol/match/v5/matches/by-puuid/{who}/ids", key, tries=TRIES, queue=FLEX, count=EACH, startTime=int(time.time()) - DAYS * 86400) or []
        for m in ids:
            if m in store.seen or m in ours or store.total >= want:
                continue
            match = riot(REGION, f"/lol/match/v5/matches/{m}", key, tries=TRIES)
            if match and patch_of(match["info"]["gameVersion"]) not in newest:
                store.seen.add(m)
                break  # newest first, so the rest are older still
            tl = riot(REGION, f"/lol/match/v5/matches/{m}/timeline", key, tries=TRIES) if match and describe(match, tier) else None
            game = slim(match, tl, tier) if tl else None
            store.seen.add(m)  # only now: if the key dies between the two calls, this game is read again next time
            if game:
                store.new.append(game)
                if len(store.new) >= PART:
                    store.flush()
                    rate = (store.total - had) / (time.time() - began) * 3600
                    print(f"{time.strftime('%d %b %H:%M')}  {store.total} of {want}, {rate:,.0f} an hour, about {(want - store.total) / rate:.1f} hours left", flush=True)
        store.players.pop()
    store.players = []
    store.flush()
    print(f"done: {store.total} games in {store.dir}")


def main() -> None:
    key = (HERE / "riot_key.txt").read_text(encoding="utf-8-sig").strip()
    store = Store(OUT, key)
    if sys.argv[1:] == ["status"]:
        newest = max((f.stat().st_mtime for f in OUT.glob("part_*.gz")), default=0)
        print(f"{store.saved} games saved" + (f", last at {time.strftime('%d %b %H:%M', time.localtime(newest))}" if newest else ""))
        return
    from poster import Art  # only for Riot's public version list

    put(OUT / "versions.json", Art._get(f"{Art.BASE}/api/versions.json"))
    if sys.platform == "win32":  # keep the laptop awake while this runs; Windows forgets it when the program ends
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    try:
        collect(int(sys.argv[1]) if len(sys.argv) > 1 else 20000, key, store)
    finally:
        store.flush()  # Ctrl+C, a dead key or an error keeps everything read so far


if __name__ == "__main__":
    main()
