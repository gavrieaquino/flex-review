"""Puts every saved test result into MLflow, so they can be browsed and compared in one place. It only reads results: no test is run again.

A result that hasn't changed is skipped, and a changed one becomes a new run beside the old one.

Run:  docker compose up -d     then open http://localhost:5001
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from flexreview.paths import ROOT

RESULTS, DEEP, EXPERIMENT = ROOT / "reports" / "results", 3, "flex-review"


def leaves(x: object, name: str = "", depth: int = 0) -> dict[str, object]:
    """Single values with the path to each, like `groups/high/miss`. Lists and anything deeper stay in the attached file."""
    if isinstance(x, dict):
        return {k: v for key, part in x.items() if depth < DEEP for k, v in leaves(part, f"{name}/{key}" if name else str(key), depth + 1).items()}
    return {} if isinstance(x, list) or x is None or not name else {re.sub(r"[^\w\-. /]", "_", name)[:250]: x}


def split(values: dict[str, object]) -> tuple[dict[str, float], dict[str, str]]:
    """Numbers to compare, and everything else (yes or no, words) as plain settings."""
    numbers = {k: float(v) for k, v in values.items() if isinstance(v, int | float) and not isinstance(v, bool)}
    return numbers, {k: str(v)[:500] for k, v in values.items() if k not in numbers}


def mark(text: bytes) -> str:
    return hashlib.sha256(text.replace(b"\r\n", b"\n")).hexdigest()[:16]


def record(folder: Path = RESULTS) -> list[str]:
    import mlflow  # only in the MLflow image, so the rest of the project doesn't need it

    mlflow.set_experiment(EXPERIMENT)
    new = []
    for file in sorted(folder.glob("*.json")):
        text = file.read_bytes()
        if mlflow.search_runs(experiment_names=[EXPERIMENT], filter_string=f"tags.result = '{file.stem}' and tags.content = '{mark(text)}'", output_format="list"):
            continue
        numbers, words = split(leaves(json.loads(text)))
        with mlflow.start_run(run_name=file.stem.replace("_", " "), tags={"result": file.stem, "content": mark(text)}):
            mlflow.log_metrics(numbers)
            mlflow.log_params(words)
            mlflow.log_artifact(str(file))
        new.append(file.stem)
    return new


if __name__ == "__main__":
    done = record()
    print(f"{len(done)} new: {', '.join(done)}" if done else "Nothing new.")
