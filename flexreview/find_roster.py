"""Work out the stack's roster from one player's Ranked Flex history and write stack.json.

Regulars are the teammates who show up most often; randoms rarely repeat. Prints how often each one played so the
owner can check the list. Later, pull_stack.py keeps every game where five of the roster played, whoever sat out.

Run:  .venv/Scripts/python.exe -m flexreview.find_roster "Name#TAG" [roster size]      (default 7, counting you)
"""

from __future__ import annotations

import json
import sys
import urllib.parse
from collections import Counter

from flexreview.paths import ROOT
from flexreview.pull_stack import FLEX, riot

GAMES, AT_LEAST = 60, 3  # games to look through; games together before someone counts as a regular


def regulars(matches: list[dict], me: str, size: int) -> list[tuple[str, int]]:
    """(Riot ID, games together), most frequent first. `matches` is newest first, so names are the latest ones used."""
    count: Counter = Counter()
    name: dict[str, str] = {}
    for m in matches:
        parts = m["info"]["participants"]
        team = next((p["teamId"] for p in parts if p["puuid"] == me), None)
        for p in parts:
            if p["teamId"] == team and p["puuid"] != me:
                count[p["puuid"]] += 1
                name.setdefault(p["puuid"], f"{p['riotIdGameName']}#{p['riotIdTagline']}")
    return [(name[p], n) for p, n in count.most_common(size - 1) if n >= AT_LEAST]


def main() -> None:
    if len(sys.argv) < 2 or "#" not in sys.argv[1]:
        raise SystemExit('usage: python -m flexreview.find_roster "Name#TAG" [roster size]')
    if not (ROOT / "riot_key.txt").exists():
        raise SystemExit("riot_key.txt is missing. See README.md, 'Setup'.")
    me, size = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 7
    key = (ROOT / "riot_key.txt").read_text(encoding="utf-8-sig").strip()
    cfg = json.loads((ROOT / "stack.example.json").read_text(encoding="utf-8"))
    user, _, tag = me.partition("#")
    a = riot(cfg["account_region"], f"/riot/account/v1/accounts/by-riot-id/{urllib.parse.quote(user)}/{urllib.parse.quote(tag)}", key)
    if not a:
        raise SystemExit(f"no Riot account called {me}")
    ids = riot(cfg["match_region"], f"/lol/match/v5/matches/by-puuid/{a['puuid']}/ids", key, queue=FLEX, count=GAMES) or []
    print(f"reading {len(ids)} flex games, about {len(ids) * 1.5 / 60:.0f} minutes", flush=True)
    matches = [m for i in ids if (m := riot(cfg["match_region"], f"/lol/match/v5/matches/{i}", key))]
    found = regulars(matches, a["puuid"], size)
    for n, c in found:
        print(f"{c:>3} of {len(matches)} games  {n}")
    if len(found) < 4:
        raise SystemExit("fewer than four regulars found, so stack.json was not written")
    cfg["players"] = [me, *(n for n, _ in found)]
    (ROOT / "stack.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote stack.json with {len(cfg['players'])} players")


if __name__ == "__main__":
    main()
