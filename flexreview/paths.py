"""Where everything lives: data/, reports/, practice.json, riot_key.txt and stack.json all sit in the repo root, one level up."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
