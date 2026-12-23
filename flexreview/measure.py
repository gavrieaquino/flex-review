"""Everything the review measures about one game, from one team's side. Pro games and the stack's games share this."""

from __future__ import annotations

import math

from flexreview.timeline import PITS, ROLES, near, zone

TOP, JNG, MID, BOT, SUP = range(5)

# What the one-game report judges against pro teams: key -> (label, True if higher is better)
MEASURES = {**{f"gold15_{r}": (f"{n} gold lead at 15 min", True)
               for r, n in zip(ROLES, ("Top", "Jungle", "Mid", "Bot", "Support"))},
            "deaths15": ("Deaths before 15 min, us minus them", False), "alone": ("Deaths caught alone, us minus them", False),
            "setup": ("Players at dragon and Baron, us minus them", True)}


def state(g: dict, minute: int, blue: bool) -> list[float]:
    """The position at a minute, us minus them, as the win-chance model sees it."""
    us, them, mine, theirs = (0, 5, 100, 200) if blue else (5, 0, 200, 100)
    f, now = g["frames"][minute], minute * 60
    gold = [sum(f[s + i][2] for i in range(5)) for s in (us, them)]
    xp = sum(f[us + i][3] - f[them + i][3] for i in range(5))

    def lead(rows: list, since: float = 0) -> int:
        return sum((r[1] == mine) - (r[1] == theirs) for r in rows if since < r[0] <= now)

    dragons = [m for m in g["monsters"] if m[2] == "DRAGON"]
    baron = lead([m for m in g["monsters"] if m[2] == "BARON_NASHOR"], now - 180)
    return [(gold[0] - gold[1]) / 1000, 100 * (gold[0] - gold[1]) / sum(gold), xp / 1000, 100 * xp / max(1, sum(p[3] for p in f)),
            lead(g["towers"]), lead(dragons), baron]


def win_chance(g: dict, blue: bool, model: list[float]) -> list[float]:
    """Win chance in percent at every minute, going by pro games in the same position."""
    out = [50.0, 50.0]
    for m in range(2, len(g["frames"])):
        z = sum(a * b for a, b in zip(state(g, m, blue), model))
        out.append(100 / (1 + math.exp(-z)))
    return out[:len(g["frames"])]


def alone(g: dict, kill: list, us: int) -> bool:
    """A death to two or more enemies with no teammate close by (closest snapshot) and none helping."""
    t, _, victim, helpers, x, y = kill
    if len(helpers) < 1 or x is None:
        return False
    f = g["frames"][min(len(g["frames"]) - 1, round(t / 60))]
    return not any(near(f[us + i], (x, y), 3000) for i in range(5) if us + i + 1 != victim)


def swap_minute(frames: list, base: int) -> int | None:
    """First minute the bot laner takes over mid: in mid lane for 3 of 4 minutes while the mid laner is there for at
    most 1 of the same 4. Checked from minute 3, so an early lane swap is not missed."""
    z = [(zone(*f[base + MID][:2]), zone(*f[base + BOT][:2])) for f in frames]
    for m in range(3, len(z) - 3):
        w = z[m:m + 4]
        if w[0][1] == "mid" and sum(b == "mid" for _, b in w) >= 3 and sum(a == "mid" for a, _ in w) <= 1:
            return m
    return None


def measure(g: dict, blue: bool) -> dict:
    """All values are 'us': gold and deaths are us minus them; firsts are True if we got it, None if nobody did."""
    us, them, mine, theirs = (0, 5, 100, 200) if blue else (5, 0, 200, 100)
    fr, ids = g["frames"], range(us + 1, us + 6)
    out: dict = {"minutes": len(fr) - 1}
    if len(fr) > 15:
        lanes = [fr[15][us + i][2] - fr[15][them + i][2] for i in range(5)]
        out["gold15"] = sum(lanes)
        out.update({f"gold15_{r}": v for r, v in zip(ROLES, lanes)})
        early = [k for k in g["kills"] if k[0] <= 900]
        ours = [k[2] - us for k in early if k[2] in ids]
        out["deaths15"] = len(ours) - (len(early) - len(ours))
        out["our_deaths15"] = len(ours)
    if len(fr) > 25:
        out["gold25"] = sum(fr[25][us + i][2] - fr[25][them + i][2] for i in range(5))

    def first(rows: list) -> bool | None:
        return rows[0][1] == mine if rows else None

    out["firstdragon"] = first([m for m in g["monsters"] if m[2] == "DRAGON"])
    out["firstherald"] = first([m for m in g["monsters"] if m[2] == "RIFTHERALD"])
    out["firstbaron"] = first([m for m in g["monsters"] if m[2] == "BARON_NASHOR"])
    out["firsttower"] = first(g["towers"])
    out["firstmidtower"] = first([t for t in g["towers"] if t[2] == "MID_LANE"])
    n = {mine: 0, theirs: 0}
    for t in g["towers"]:
        n[t[1]] += 1
        if n[t[1]] == 3:
            out["firsttothreetowers"] = t[1] == mine
            break
    out["grubs"] = sum(1 if m[1] == mine else -1 for m in g["monsters"] if m[2] == "HORDE")
    out["swap"] = swap_minute(fr, us)
    out["their_swap"] = swap_minute(fr, them)
    out["bot_tower_min"] = next((t[0] / 60 for t in g["towers"] if t[2] == "BOT_LANE"), None)
    out["objectives"] = objectives(g, us, them, mine)
    out["our_alone"] = sum(alone(g, k, us) for k in g["kills"] if k[2] in ids)
    out["their_alone"] = sum(alone(g, k, them) for k in g["kills"] if them < k[2] <= them + 5)
    out["alone"] = out["our_alone"] - out["their_alone"]
    if len(out["objectives"]) >= 2:
        out["setup"] = sum(o["near_us"] - o["near_them"] for o in out["objectives"]) / len(out["objectives"])
    return out


def objectives(g: dict, us: int, them: int, mine: int) -> list[dict]:
    """Each dragon and Baron: who took it, who had more players near the pit at the last snapshot 15-75 s before,
    and whether either team lost a player in the minute before it fell."""
    out = []
    for t, team, kind in g["monsters"]:
        if kind not in ("DRAGON", "BARON_NASHOR"):
            continue
        m = int((t - 15) // 60)
        if not 0 <= m < len(g["frames"]):
            continue
        f, pit = g["frames"][m], PITS[kind]
        dead = [k[2] for k in g["kills"] if t - 60 <= k[0] < t - 5]
        out.append({"kind": kind, "min": t / 60, "ours": team == mine,
                    "near_us": sum(near(f[us + i], pit) for i in range(5)),
                    "near_them": sum(near(f[them + i], pit) for i in range(5)),
                    "lost_us": sum(us < d <= us + 5 for d in dead), "lost_them": sum(them < d <= them + 5 for d in dead)})
    return out
