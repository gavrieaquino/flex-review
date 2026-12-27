"""Live draft: fills in the draft room while you are in champion select. Runs on your own PC only. Plan: docs/plans/live_draft.md.

It reads one page of the League client (the current champion select) and shows the team page at http://127.0.0.1:8796 with the draft filled in.
It only reads: it never picks, bans or hovers. The other team counts once a pick is locked, and nobody outside stack.json is looked at.

Run:  .venv/Scripts/python.exe -m flexreview.live_draft ["C:/Riot Games/League of Legends"]      (or double-click live_draft.bat)
"""

from __future__ import annotations

import base64
import json
import ssl
import sys
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from flexreview.paths import ROOT

PORT, SESSION = 8796, "/lol-champ-select/v1/session"
SEATS = {"top": 0, "jungle": 1, "middle": 2, "bottom": 3, "utility": 4}
QUEUES = {400, 440}  # normal draft (to try it out) and Ranked Flex
PAGE = ROOT / "reports" / "private" / "flex_review.html"


def session(folder: Path) -> tuple[str, dict | None]:
    """What the client says now: "closed", "waiting", or "draft" with the champion select."""
    try:
        _, _, port, password, _ = (folder / "lockfile").read_text().split(":")  # the client writes a new password here every time it starts
        ask = urllib.request.Request(f"https://127.0.0.1:{int(port)}{SESSION}", headers={"Authorization": "Basic " + base64.b64encode(f"riot:{password}".encode()).decode()})
        # The client signs its own certificate. This only ever talks to this PC.
        with urllib.request.urlopen(ask, context=ssl._create_unverified_context(), timeout=4) as r:
            return "draft", json.load(r)
    except urllib.error.HTTPError as e:
        return ("waiting" if e.code == 404 else "closed"), None
    except (OSError, ValueError):
        return "closed", None


def draft_of(s: dict, champs: dict[int, str], stack: dict[str, str]) -> dict:
    """The champion select as the draft room wants it: champions by seat, bans, who plays what, and whose turn it is on our side."""
    mine, theirs = s.get("myTeam", []), s.get("theirTeam", [])
    actions = [a for group in s.get("actions", []) for a in group]
    now = [a for a in actions if a.get("isInProgress") and a.get("isAllyAction")]
    seat = {p["cellId"]: SEATS.get(p.get("assignedPosition")) for p in mine}
    if None in seat.values() or len(set(seat.values())) < len(seat):  # no roles in this queue: keep the order on screen
        seat = {p["cellId"]: i for i, p in enumerate(mine)}
    hover = {a["actorCellId"]: a["championId"] for a in now if a["type"] == "pick"}  # our own hovers, which the client shows us too
    us, who, new = [None] * 5, [None] * 5, 0
    for p in mine:
        i, number = seat[p["cellId"]], p.get("championId") or hover.get(p["cellId"]) or 0
        us[i] = champs.get(number)
        new += bool(number > 0 and number not in champs)
        if p.get("nameVisibilityType") in ("VISIBLE", "UNHIDDEN"):
            who[i] = stack.get(f"{p.get('gameName')}#{p.get('tagLine')}".casefold())
    # The client's data also holds what the other team is hovering. The game doesn't show us that, so only locked picks count.
    locked = [p["championId"] for p in theirs if (p.get("championId") or 0) > 0]
    new += sum(n not in champs for n in locked)
    bans = {ally: [champs[a["championId"]] for a in actions if a["type"] == "ban" and a.get("completed") and a.get("isAllyAction") is ally and a["championId"] in champs] for ally in (True, False)}
    turn = min(now, key=lambda a: a["actorCellId"] != s.get("localPlayerCellId"), default=None)  # yours first when two of us pick at once
    return {"us": us, "them": [champs[n] for n in locked if n in champs], "who": who, "usBans": bans[True][:5], "themBans": bans[False][:5], "new": new,
            "blue": (mine[0].get("team") == 1) if mine else True, "turn": [turn["type"], seat.get(turn["actorCellId"], 0)] if turn else None}


def champions() -> dict[int, str]:
    from flexreview.poster import Art
    from flexreview.research.draft import key_of

    return {int(c["key"]): key_of(c["id"]) for c in json.loads((Art().dir / "championFull.json").read_text(encoding="utf-8"))["data"].values()}


def stack() -> dict[str, str]:
    names = json.loads((ROOT / "stack.json").read_text(encoding="utf-8-sig"))["players"]
    return {n.casefold(): n.split("#")[0] for n in names}


def serve(read: Callable[[], tuple[str, dict | None]], champs: dict[int, str], names: dict[str, str], page: Path = PAGE, port: int = PORT) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            # Only this PC can connect. Checking the name as well stops a website from reaching in through a made-up address.
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                return self.answer(403, "text/plain", b"")
            if self.path == "/live":
                state, s = read()
                if s and s.get("queueId") not in QUEUES:
                    state, s = "other", None
                return self.answer(200, "application/json", json.dumps({"state": state, "draft": draft_of(s, champs, names) if s else None, "page": page.stat().st_mtime if page.exists() else None}).encode())
            if self.path == "/":
                try:
                    return self.answer(200, "text/html; charset=utf-8", page.read_bytes())
                except OSError:
                    return self.answer(404, "text/plain", b"Make the page first: python -m flexreview.team_page")
            return self.answer(404, "text/plain", b"")

        def answer(self, code: int, kind: str, body: bytes) -> None:
            self.send_response(code)
            for k, v in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store", "X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff"}.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            pass

    class Server(ThreadingHTTPServer):
        allow_reuse_address = False  # on Windows, reuse would let a second copy take the same port
        daemon_threads = True

    return Server(("127.0.0.1", port), Handler)


def main() -> None:
    folder, address = Path(sys.argv[1] if len(sys.argv) > 1 else "C:/Riot Games/League of Legends"), f"http://127.0.0.1:{PORT}/#draft"
    if not folder.is_dir():
        raise SystemExit(f"League isn't in {folder}. Give its folder after the command.")
    try:
        server = serve(lambda: session(folder), champions(), stack())
    except OSError:
        print("Live draft is already running. Opening it.")
        webbrowser.open(address)
        return
    print(f"Live draft is on: {address}\nLeave this window open while you play. Close it to stop.")
    webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
