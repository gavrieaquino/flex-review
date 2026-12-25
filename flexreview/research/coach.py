"""The decision coach: a price in win chance for each play. Plan and pass marks: docs/plans/decision_coach.md.

A moment is the last minute frame plus every event since, so the models never see anything that hasn't happened yet. Both models
answer from one team's side, and swapping the teams gives the opposite answer.

Run:  .venv/Scripts/python.exe -m flexreview.research.coach prepare     turn collected games into numbers (repeat any time; only new files are read)
      .venv/Scripts/python.exe -m flexreview.research.coach train       learn from the oldest 16,000 games and save both models
      .venv/Scripts/python.exe -m flexreview.research.coach test        the final check on the newest 4,000. Runs once
"""

from __future__ import annotations

import gzip
import json
import math
import sys
from collections.abc import Iterator

import numpy as np

from flexreview.paths import ROOT

RAW, CACHE, MODEL, RESULT = ROOT / "data" / "ranked", ROOT / "data" / "coach", ROOT / "data" / "coach" / "model.pt", ROOT / "reports" / "results" / "coach_result.json"
LEARN, TUNE, CHECK = 14000, 2000, 4000
FIRST_MINUTE = 3  # nothing to judge before this

# One player: gold, XP, CS, x, y, position known, dead, minutes until back. One team: towers, inhibitors down, dragons, grubs, Heralds, Baron on, Elder on.
P, T = 8, 7
SIZE = 10 * P + 2 * T + 2  # then the clock and the side (+1 blue, -1 red)
XP = (0, 280, 660, 1140, 1720, 2400, 3180, 4060, 5040, 6120, 7300, 8580, 9960, 11440, 13020, 14700, 16480, 18360)
RESPAWN = (10, 10, 12, 12, 14, 16, 20, 25, 28, 32.5, 35, 37.5, 40, 42.5, 45, 47.5, 50, 52.5)
KINDS = ("death before 15", "death after 15", "first tower", "other tower", "inhibitor", "dragon", "Elder Dragon", "Void Grubs", "Herald", "Baron")
MONSTERS = {"DRAGON": (2, "dragon"), "HORDE": (3, "Void Grubs"), "RIFTHERALD": (4, "Herald"), "BARON_NASHOR": (5, "Baron"), "ELDER": (6, "Elder Dragon")}
LASTS = {"BARON_NASHOR": 180, "ELDER": 150}  # seconds the buff is on
# Team gold and XP paid at once (thousands), so a play counts before the next minute's numbers arrive. Estimated from 650 games' minute frames.
PAYS = {"BARON_NASHOR": (0.75, 3.2), "ELDER": (0.73, 3.25), "OUTER_TURRET": (0.42, 0), "INNER_TURRET": (0.49, 0), "BASE_TURRET": (0.52, 0)}


def respawn(xp: float, sec: float) -> float:
    """Seconds dead, to about 2 seconds. Checked on positions, and on repeat deaths: 7 of 70,835 came sooner than this."""
    m, level = sec / 60, max(1, sum(xp >= x for x in XP))

    def halves(a: float, b: float) -> int:
        return math.ceil(2 * max(0.0, min(m, b) - a))

    return RESPAWN[level - 1] * (1 + min(0.5, 0.00425 * halves(15, 30) + 0.003 * halves(30, 45) + 0.0145 * halves(45, 55)))


def elders(monsters: list) -> list:
    """Riot's saved name for Elder is also DRAGON, but once a team has four dragons, every later one is Elder."""
    out, taken = [], {100: 0, 200: 0}
    for t, team, name in sorted(monsters, key=lambda m: m[0]):
        if name == "DRAGON":
            name = "ELDER" if max(taken.values()) >= 4 else name
            taken[team] += name == "DRAGON"
        out.append([t, team, name])
    return out


class Walk:
    """Goes through a game in time order and gives the position at any moment, from blue's side."""

    def __init__(self, g: dict) -> None:
        self.frames, self.gold = g["frames"], {(round(t, 3), v): (b, s) for t, v, b, s in g.get("kill_gold", [])}
        ev = [(k[0], "kill", k) for k in g["kills"]] + [(t[0], "tower", t) for t in g["towers"]] + [(i[0], "inhibitor", i) for i in g.get("inhibitors", [])]
        ev += [(m[0], "monster", m) for m in elders(g["monsters"]) if m[2] in MONSTERS]
        self.events = sorted(ev, key=lambda e: e[0])
        self.back = np.zeros(10)  # second each player is alive again
        self.team = np.zeros((2, T))
        self.inhibitors: tuple[list, list] = ([], [])
        self.nexus: tuple[list, list] = ([], [])
        self.buff = {k: [-1e9, -1e9] for k in LASTS}
        self.minute, self.base, self.extra = -1, np.zeros((10, 6)), np.zeros((10, 2))

    def turn(self, sec: float) -> None:
        """Load the newest frame at or before this second. Its gold already includes everything up to then."""
        m = min(int(sec // 60), len(self.frames) - 1)
        if m == self.minute:
            return
        self.minute = m
        self.extra[:] = 0
        for i, p in enumerate(self.frames[m]):
            if p:
                known = p[0] is not None
                self.base[i] = (p[2] / 1000, p[3] / 1000, p[4] / 100, (p[0] or 0) / 15000 if known else 0, (p[1] or 0) / 15000 if known else 0, known)

    def apply(self, sec: float, kind: str, e: list) -> None:
        self.turn(sec)
        if kind == "kill":
            _, killer, victim, helpers, *_ = e
            if 1 <= victim <= 10:
                self.back[victim - 1] = sec + respawn(self.base[victim - 1][1] * 1000, sec)
            bounty, shutdown = self.gold.get((round(sec, 3), victim), (300, 0))
            if 1 <= killer <= 10:
                self.extra[killer - 1, 0] += (bounty + shutdown) / 1000
            for h in (h for h in helpers if 1 <= h <= 10):
                self.extra[h - 1, 0] += 0.5 * bounty / 1000 / len(helpers)
            return
        side = 0 if e[1] == 100 else 1
        what = e[3] if kind == "tower" else e[2] if kind == "monster" else ""
        self.extra[5 * side:5 * side + 5] += np.array(PAYS.get(what, (0, 0))) / 5
        if what == "NEXUS_TURRET":
            self.nexus[side].append(sec)
        elif kind == "tower":
            self.team[side][0] += 1
        elif kind == "inhibitor":
            self.inhibitors[side].append(sec)
        elif what in LASTS:
            self.buff[what][side] = sec
        else:
            self.team[side][MONSTERS[what][0]] += 1

    def look(self, sec: float) -> np.ndarray:
        self.turn(sec)
        out = np.empty(SIZE, dtype=np.float32)
        players = out[:10 * P].reshape(10, P)
        players[:, :6] = self.base
        players[:, :2] += self.extra
        left = np.maximum(0, self.back - sec) / 60
        players[:, 6], players[:, 7] = left > 0, left
        team = self.team.copy()
        for s in (0, 1):
            team[s][0] += sum(sec - x < 180 for x in self.nexus[s])  # nexus towers come back after 3 minutes
            team[s][1] = sum(sec - x < 300 for x in self.inhibitors[s])
            team[s][5:7] = [sec - self.buff[k][s] < LASTS[k] for k in ("BARON_NASHOR", "ELDER")]
        out[10 * P:10 * P + 2 * T] = team.ravel()
        out[-2], out[-1] = sec / 1800, 1
        return out


def moments(g: dict, times: list[float]) -> np.ndarray:
    """The position at each of these seconds (in rising order), with every event up to and including that second."""
    w, k, out = Walk(g), 0, []
    for t in times:
        while k < len(w.events) and w.events[k][0] <= t:
            w.apply(*w.events[k])
            k += 1
        out.append(w.look(t))
    return np.array(out, dtype=np.float32).reshape(-1, SIZE)


def plays(g: dict) -> Iterator[tuple[float, str, int, list, np.ndarray, np.ndarray]]:
    """(second, kind, side that gained: 0 blue or 1 red, the event, position just before, position just after)."""
    w, towers = Walk(g), 0
    for sec, kind, e in w.events:
        before = w.look(sec)
        w.apply(sec, kind, e)
        if kind == "kill":
            name, side = "death before 15" if sec < 900 else "death after 15", 1 if e[2] <= 5 else 0
        else:
            side = 0 if e[1] == 100 else 1
            name = MONSTERS[e[2]][1] if kind == "monster" else kind
            if kind == "tower":
                name, towers = "other tower" if towers else "first tower", towers + 1
        if sec >= FIRST_MINUTE * 60:  # the models learn nothing earlier than this
            yield sec, name, side, e, before, w.look(sec)


def swap(x: np.ndarray) -> np.ndarray:
    """The same moments from the other team's side. The map is mirrored so that each team's own base is bottom left and top stays top."""
    out = x.copy()
    a, b = 5 * P, 10 * P
    out[:, :a], out[:, a:b] = x[:, a:b], x[:, :a]
    out[:, b:b + T], out[:, b + T:b + 2 * T] = x[:, b + T:b + 2 * T], x[:, b:b + T]
    q = out[:, :b].reshape(-1, 10, P)
    known = q[:, :, 5]
    q[:, :, 3], q[:, :, 4] = (1 - q[:, :, 4]) * known, (1 - q[:, :, 3]) * known
    out[:, -1] = -x[:, -1]
    return out


def simple_inputs(x: np.ndarray) -> np.ndarray:
    """What the simple model sees: team leads, the same leads times the clock, and the side."""
    q, t = x[:, :10 * P].reshape(-1, 10, P), x[:, 10 * P:10 * P + 2 * T].reshape(-1, 2, T)
    us, them = q[:, :5].sum(1), q[:, 5:].sum(1)
    d = us - them
    lead = np.column_stack([d[:, 0], 100 * d[:, 0] / (us[:, 0] + them[:, 0] + 1e-6), d[:, 1], 100 * d[:, 1] / (us[:, 1] + them[:, 1] + 1e-6), d[:, 6], d[:, 7], t[:, 0] - t[:, 1]])
    return np.column_stack([lead, lead * (x[:, -2:-1] - 0.7), x[:, -1]]).astype(np.float64)


def fit_simple(x: np.ndarray, y: np.ndarray, w: np.ndarray, ridge: float = 1.0) -> np.ndarray:
    """Weighted logistic regression with no constant, so swapping the teams swaps the answer."""
    z = simple_inputs(x)
    scale = np.maximum(z.std(0), 1e-9)
    z /= scale
    b = np.zeros(z.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-z @ b))
        step = np.linalg.solve((z * (w * p * (1 - p))[:, None]).T @ z + ridge * np.eye(len(b)), z.T @ (w * (y - p)) - ridge * b)
        b += step
        if np.abs(step).max() < 1e-8:
            break
    return b / scale


def network(hidden: int, drop: float):
    from torch import nn

    return nn.Sequential(nn.Linear(SIZE, hidden), nn.ReLU(), nn.Dropout(drop), nn.Linear(hidden, hidden), nn.ReLU(), nn.Dropout(drop), nn.Linear(hidden, 1))


def fit_network(x: np.ndarray, y: np.ndarray, w: np.ndarray, vx: np.ndarray, vy: np.ndarray, vg: np.ndarray, hidden: int, drop: float, seed: int, epochs: int = 40, patience: int = 4, batch: int = 2048) -> tuple:
    """Train one network; keep the version that does best on the tuning games. Returns (weights, mean, spread, tuning error, rounds)."""
    import torch

    torch.manual_seed(seed)
    mean, std = x.mean(0), np.maximum(x.std(0), 1e-3)
    mean[-1], std[-1] = 0, 1  # the side is always +1 here, so it has no spread to scale by
    net = network(hidden, drop)
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-2)
    order = np.random.default_rng(seed)
    best = (np.inf, None, 0)
    for epoch in range(epochs):
        net.train()
        for idx in np.array_split(order.permutation(len(x)), max(1, len(x) // batch)):
            a = x[idx]
            z = [net(torch.from_numpy((s - mean) / std).float()).squeeze(1) for s in (a, swap(a))]
            loss = (torch.nn.functional.binary_cross_entropy_with_logits(z[0] - z[1], torch.from_numpy(y[idx]).float(), reduction="none") * torch.from_numpy(w[idx]).float()).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        weights = {k: v.detach().clone() for k, v in net.state_dict().items()}
        err = game_errors(sigmoid(network_logit([{"hidden": hidden, "weights": weights, "mean": mean, "std": std}], vx)), vy, vg).mean()
        if err < best[0] - 1e-5:
            best = (err, weights, epoch + 1)
        elif epoch + 1 - best[2] >= patience:
            break
    return best[1], mean, std, float(best[0]), best[2]


def network_logit(nets: list[dict], x: np.ndarray) -> np.ndarray:
    import torch

    out = np.zeros(len(x))
    with torch.no_grad():
        for n in nets:
            net = network(n["hidden"], 0.0)
            net.load_state_dict(n["weights"])
            net.eval()
            for i in range(0, len(x), 65536):
                a = x[i:i + 65536]
                z = [net(torch.from_numpy((s - n["mean"]) / n["std"]).float()).squeeze(1).numpy() for s in (a, swap(a))]
                out[i:i + 65536] += (z[0] - z[1]) / len(nets)
    return out


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-z))


def game_errors(p: np.ndarray, y: np.ndarray, game: np.ndarray) -> np.ndarray:
    """Log loss averaged within each game first, so long games don't count for more."""
    p = np.clip(p, 1e-6, 1 - 1e-6)
    _, k = np.unique(game, return_inverse=True)
    return np.bincount(k, -(y * np.log(p) + (1 - y) * np.log(1 - p))) / np.bincount(k)


def calibration(p: np.ndarray, y: np.ndarray, w: np.ndarray) -> float:
    """Average distance in points between the stated and real win rate, over ten equal groups."""
    return float(100 * np.mean([abs(np.average(p[i], weights=w[i]) - np.average(y[i], weights=w[i])) for i in np.array_split(np.argsort(p), 10)]))


# ---------- collected games to numbers

def prepare() -> None:
    """One small file of numbers for each raw file: a random moment in each minute (for learning) and every whole minute (for checking)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    for f in sorted(RAW.glob("part_*.jsonl.gz")):
        out = CACHE / f"{f.name.split('.')[0]}.npz"
        if out.exists() and out.stat().st_mtime > f.stat().st_mtime:
            continue
        rng = np.random.default_rng(int(f.name[5:10]))
        rows, marks, date, win, line = [], [], [], [], []
        with gzip.open(f, "rt", encoding="utf-8") as lines:
            for n, text in enumerate(lines):
                g = json.loads(text)
                if "kill_gold" not in g or len(g["frames"]) <= FIRST_MINUTE + 1:
                    continue
                m = np.arange(FIRST_MINUTE, len(g["frames"]) - 1)
                rows.append(moments(g, list(np.minimum(60 * (m + rng.random(len(m))), 60 * g["info"]["minutes"]))))  # never after the end
                marks.append(moments(g, list(60.0 * m)))
                date.append(g["info"]["date"])
                win.append(g["info"]["win"])
                line.append(n)
        if rows:
            half = out.with_suffix(".tmp.npz")  # a stopped run must not leave half a file under the real name
            np.savez_compressed(half, rows=np.concatenate(rows), marks=np.concatenate(marks), sizes=[len(r) for r in rows], date=date, win=win, line=line, part=int(f.name[5:10]))
            half.replace(out)


def index() -> list[tuple[int, int, int]]:
    """(date, raw file, line) for every prepared game, oldest first."""
    out = []
    for f in CACHE.glob("part_?????.npz"):
        d = np.load(f)
        out += [(int(a), int(d["part"]), int(b)) for a, b in zip(d["date"], d["line"])]
    return sorted(out)


def load(wanted: list[tuple[int, int, int]], what: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(moments, did blue win, game number) for these games."""
    parts: dict[int, set] = {}
    for _, p, n in wanted:
        parts.setdefault(p, set()).add(n)
    xs, ys, gs = [], [], []
    for p, lines in sorted(parts.items()):
        d = np.load(CACHE / f"part_{p:05d}.npz")
        x, ends = d[what], np.cumsum(d["sizes"])
        for n, end, size, win in zip(d["line"], ends, d["sizes"], d["win"]):
            if int(n) in lines:
                xs.append(x[end - size:end])
                ys.append(np.full(size, float(win), dtype=np.float32))
                gs.append(np.full(size, p * 1000 + n))
    return np.concatenate(xs), np.concatenate(ys), np.concatenate(gs)


def raw_games(keep: dict[int, set]) -> Iterator[dict]:
    """These games again in full, one at a time. `keep` holds the lines wanted from each raw file."""
    for p, lines in sorted(keep.items()):
        with gzip.open(RAW / f"part_{p:05d}.jsonl.gz", "rt", encoding="utf-8") as f:
            yield from (json.loads(t) for n, t in enumerate(f) if n in lines)


def even(game: np.ndarray) -> np.ndarray:
    """Weights that give each game the same say, averaging 1."""
    _, k, c = np.unique(game, return_inverse=True, return_counts=True)
    return (len(game) / len(c) / c[k]).astype(np.float32)


def split(games: list) -> tuple[list, list, list]:
    """Oldest for learning, next for tuning, newest for the one final check."""
    need = LEARN + TUNE + CHECK
    if len(games) < need:
        raise SystemExit(f"{len(games):,} games are ready; the plan needs {need:,}.")
    games = games[-need:]
    return games[:LEARN], games[LEARN:LEARN + TUNE], games[LEARN + TUNE:]


# ---------- learning and the final check

def learn(tx: np.ndarray, ty: np.ndarray, tg: np.ndarray, vx: np.ndarray, vy: np.ndarray, vg: np.ndarray, log=print) -> dict:
    """Fit both models. The network's size is chosen on the tuning games, then five are trained and averaged."""
    w = even(tg)
    simple = fit_simple(tx, ty, w)
    log(f"simple model, tuning error {game_errors(sigmoid(simple_inputs(vx) @ simple), vy, vg).mean():.4f}")
    tried = []
    for hidden, drop in ((32, 0.1), (32, 0.4), (96, 0.1), (96, 0.4)):
        *_, err, rounds = fit_network(tx, ty, w, vx, vy, vg, hidden, drop, seed=0)
        tried.append((err, hidden, drop))
        log(f"network {hidden} wide, dropout {drop}: tuning error {err:.4f} after {rounds} rounds")
    _, hidden, drop = min(tried)
    nets = []
    for seed in range(1, 6):
        weights, mean, std, *_ = fit_network(tx, ty, w, vx, vy, vg, hidden, drop, seed)
        nets.append({"hidden": hidden, "weights": weights, "mean": mean, "std": std})
    log(f"five networks averaged, tuning error {game_errors(sigmoid(network_logit(nets, vx)), vy, vg).mean():.4f}")
    return {"simple": simple, "nets": nets, "hidden": hidden, "drop": drop}


def chance(model: dict, which: str, x: np.ndarray) -> np.ndarray:
    """Blue's win chance, 0 to 1."""
    return sigmoid(simple_inputs(x) @ model["simple"] if which == "simple" else network_logit(model["nets"], x))


def judge(model: dict, marks: tuple, moment: tuple, play: dict[str, list]) -> dict:
    """Checks A, B and C of the plan. `marks` are whole minutes and `moment` random ones, each (positions, did blue win, game).
    `play` holds, for each kind, (side that gained, did blue win, before, after)."""
    x, y, game = marks
    out: dict = {"games": len(np.unique(game))}
    err = {k: game_errors(chance(model, k, x), y, game) for k in ("simple", "network")}
    d = err["network"] - err["simple"]
    rng = np.random.default_rng(20261223)
    lo, hi = np.quantile([rng.choice(d, len(d)).mean() for _ in range(2000)], [0.025, 0.975])
    out["A"] = {"simple": float(err["simple"].mean()), "network": float(err["network"].mean()), "difference": float(d.mean()), "low": float(lo), "high": float(hi), "pass": bool(hi < 0)}
    for k in ("simple", "network"):
        gaps = [calibration(chance(model, k, a), b, even(c)) for a, b, c in (marks, moment)]
        out[k] = {"B": gaps, "B_pass": max(gaps) <= 2, "C": {kind: price_check(model, k, rows) for kind, rows in play.items() if len(rows) >= 100}}
    ok = {k: out[k]["B_pass"] and any(v["pass"] for v in out[k]["C"].values()) for k in ("simple", "network")}
    out["use"] = "network" if out["A"]["pass"] and ok["network"] else "simple" if ok["simple"] else "none"
    return out


def price_check(model: dict, which: str, rows: list) -> dict:
    """Is the win chance right just after this kind of play? Sides left ahead and sides left behind are judged apart, so errors can't cancel.
    'Just before' is not judged here: picking those moments by the play that follows uses the future, and even a perfect model would look wrong."""
    side, won = np.array([r[0] for r in rows]), np.array([r[1] for r in rows], dtype=float)
    before, after = (chance(model, which, np.array([r[i] for r in rows])) for i in (2, 3))
    before, after, won = (np.where(side == 0, v, 1 - v) for v in (before, after, won))
    groups = [g for g in (after >= 0.5, after < 0.5) if g.sum() >= 100]
    gaps = [100 * float(after[g].mean() - won[g].mean()) for g in groups]
    # Rare plays miss by more through luck alone. So the mark is 3 points, or what a perfect model stays within 95% of the time if that is more.
    luck = np.random.default_rng(20261224)
    lucky = [max(abs(100 * float(after[g].mean() - (luck.random(g.sum()) < after[g]).mean())) for g in groups) for _ in range(1000)] if groups else [0.0]
    mark = max(3.0, float(np.quantile(lucky, 0.95)))
    return {"plays": len(rows), "off": gaps, "mark": mark, "price": 100 * float((after - before).mean()), "pass": bool(gaps) and max(map(abs, gaps)) <= mark}


def gather(games: Iterator[dict]) -> dict[str, list]:
    out: dict[str, list] = {k: [] for k in KINDS}
    for g in games:
        for _, kind, side, _, before, after in plays(g):
            out[kind].append((side, g["info"]["win"], before, after))
    return out


def show(r: dict) -> str:
    a = r["A"]
    text = [f"A. Error on {r['games']:,} games: simple {a['simple']:.4f}, network {a['network']:.4f}, difference {a['difference']:+.4f} ({a['low']:+.4f} to {a['high']:+.4f}). {'Pass' if a['pass'] else 'Fail'}"]
    for k in ("simple", "network"):
        text.append(f"{k}: B. {r[k]['B'][0]:.1f} points off at whole minutes, {r[k]['B'][1]:.1f} at random moments. {'Pass' if r[k]['B_pass'] else 'Fail'}")
        text += [f"   C. {kind}: price {v['price']:+.1f}, off by {' and '.join(f'{x:+.1f}' for x in v['off'])} (ahead, then behind; {v['plays']:,} plays). {'Pass' if v['pass'] else 'Fail'}" for kind, v in r[k]["C"].items()]
    return "\n".join([*text, f"Use: {r['use']}"])


def main() -> None:
    import torch

    torch.set_num_threads(4)  # leaves the laptop usable
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "prepare":
        prepare()
        print(f"{len(index()):,} games ready")
    elif what == "train":
        if RESULT.exists():
            raise SystemExit("The final check has been run, so these models are fixed.")
        a, b, c = split(index())
        model = learn(*load(a, "rows"), *load(b, "marks"))
        torch.save({**model, "check": c}, MODEL)
    elif what == "test":
        if RESULT.exists():
            raise SystemExit("The final check has already been run. It is only opened once.")
        model = torch.load(MODEL, weights_only=False)
        keep: dict[int, set] = {}
        for _, p, n in model["check"]:
            keep.setdefault(p, set()).add(n)
        r = judge(model, load(model["check"], "marks"), load(model["check"], "rows"), gather(raw_games(keep)))
        RESULT.write_text(json.dumps(r, indent=1), encoding="utf-8")
        print(show(r))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
