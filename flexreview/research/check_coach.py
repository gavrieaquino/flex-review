"""Check D of docs/plans/decision_coach.md: how well the decision coach fits the stack's own games. 1.0 means it fits; below 1.0 means it is too sure of itself."""

import numpy as np
import torch

from flexreview.paths import ROOT
from flexreview.research.check_stack import fit_slope
from flexreview.research.coach import FIRST_MINUTE, MODEL, chance, moments
from flexreview.timeline import read


def main() -> None:
    torch.set_num_threads(2)
    model = torch.load(MODEL, weights_only=False)
    ps, ys = [], []
    for f in sorted((ROOT / "data" / "stack").glob("*.json.gz")):
        g = read(f)
        if len(g["frames"]) <= FIRST_MINUTE + 1:
            continue
        p = chance(model, "network", moments(g, [60.0 * m for m in range(FIRST_MINUTE, len(g["frames"]) - 1)]))
        ours = p if g["info"]["blue"] else 1 - p
        ps.append(np.clip(ours, 1e-6, 1 - 1e-6))
        ys.append(float(g["info"]["win"]))
    y, rng = np.array(ys), np.random.default_rng(20261223)
    stats = np.array([[-np.mean(np.log(p if w else 1 - p)), p.mean() - w] for p, w in zip(ps, ys)])

    def slope(games: np.ndarray) -> float:
        return fit_slope(np.concatenate([np.log(ps[i] / (1 - ps[i])) for i in games]), np.concatenate([np.full(len(ps[i]), y[i]) for i in games]))

    picks = [rng.integers(0, len(y), len(y)) for _ in range(500)]
    for name, value, boot in (("fit", slope(np.arange(len(y))), [slope(k) for k in picks]), ("error (a coin flip scores 0.693)", stats[:, 0].mean(), [stats[k, 0].mean() for k in picks]),
                              ("too hopeful for us by, in points", 100 * stats[:, 1].mean(), [100 * stats[k, 1].mean() for k in picks])):
        print(f"{name}: {value:.3f} (95% {np.quantile(boot, .025):.3f} to {np.quantile(boot, .975):.3f})")
    print(f"{len(y)} games, {y.sum():.0f} wins")


if __name__ == "__main__":
    main()
