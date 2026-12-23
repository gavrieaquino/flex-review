"""How well the pro win chance fits the stack's own games. 1.0 means it fits; below 1.0 means it is too sure of itself."""

import json

import numpy as np

from game_report import HERE
from measure import win_chance
from timeline import read


def fit_slope(z: np.ndarray, y: np.ndarray) -> float:
    b = 1.0
    for _ in range(30):
        q = 1 / (1 + np.exp(-b * z))
        b += float(np.sum(z * (y - q)) / np.sum(z * z * q * (1 - q)))
    return b


def main() -> None:
    model = json.loads((HERE / "reports" / "pro_benchmarks.json").read_text(encoding="utf-8"))["model"]
    games = [read(f) for f in sorted((HERE / "data" / "stack").glob("*.json.gz"))]
    zs = [np.array([np.log(p / (100 - p)) for p in win_chance(g, g["info"]["blue"], model)]) for g in games]
    ys = [float(g["info"]["win"]) for g in games]
    rng = np.random.default_rng(20261223)
    print(f"{len(games)} games, {sum(ys):.0f} wins")
    for lo, hi in ((2, 60), (2, 9), (10, 19), (20, 60)):
        z = [a[lo:hi + 1] for a in zs]
        y = [np.full(len(a), w) for a, w in zip(z, ys)]
        boot = []
        for _ in range(500):  # resample whole games
            k = rng.integers(0, len(games), len(games))
            boot.append(fit_slope(np.concatenate([z[i] for i in k]), np.concatenate([y[i] for i in k])))
        print(f"minutes {lo}-{hi}: {fit_slope(np.concatenate(z), np.concatenate(y)):.2f} (95% {np.quantile(boot, .025):.2f} to {np.quantile(boot, .975):.2f})")


if __name__ == "__main__":
    main()
