"""Checks on the tilt measures with made-up players. No real games."""

import random

import numpy as np

from flexreview.research.tilt import after_loss, chains, count, dead_for, gap, rates

N, BACK = 180, [s + 3 for s in range(180)]  # 30 minutes in slices of 10 seconds, always 30 seconds dead


def made_up(extra: float, games: int = 250, seed: int = 0) -> list[dict]:
    """Players die at a steady rate that differs a lot by game, with `extra` times that rate for 3 minutes after coming back."""
    rng, out = random.Random(seed), []
    for n in range(games):
        deaths = []
        for _ in range(5):
            rate, at, s, last = rng.choice((0.01, 0.03, 0.06)), [], 0, None
            while s < N:
                if rng.random() < rate * (1 + (extra if last is not None and s - last <= 18 else 0)):
                    at.append(s)
                    s = last = BACK[s]
                else:
                    s += 1
            deaths.append(at)
        out.append({"game": n, "deaths": deaths, "back": [BACK] * 5, "cells": np.minimum(np.arange(N) // 18, 13) * 5 + 2})
    return out


def test_no_tilt_gives_no_gap_even_when_some_games_are_much_worse():
    t = made_up(0)
    x = gap(count(t, rates(t)))
    assert abs(x["gap"]) < 1.5 and x["low"] < 0.5


def test_planted_tilt_is_found():
    t = made_up(1.0)
    assert gap(count(t, rates(t)))["low"] > 2


def test_death_timer_and_chains():
    assert dead_for(0, 5) == 10 and dead_for(20_000, 10) == 52.5 and dead_for(20_000, 60) == 78.75 and dead_for(20_000, 14) < dead_for(20_000, 25) < dead_for(20_000, 40)
    assert chains([10, 31, 60], BACK) == 1  # 18 slices after coming back is still soon, 26 is not


def runs(carry: float, seed: int = 3) -> list[list[dict]]:
    rng, out = np.random.default_rng(seed), []
    for _ in range(60):
        r, level = [], rng.normal()
        for i in range(5):
            bad = carry if i and not r[-1]["win"] else 0
            r.append({"win": bool(rng.random() < 0.5 + 0.1 * level), "deaths15": level + bad + rng.normal(), "cs15": float("nan") if i == 2 else rng.normal()})
        out.append(r)
    return out


def test_a_weak_session_is_not_tilt_but_a_carry_over_is():
    assert not any(m["pass"] for m in after_loss(runs(0))["measures"].values())
    x = after_loss(runs(1.0))
    assert x["measures"]["deaths15"]["pass"] and x["measures"]["deaths15"]["difference"] > 0.4 and not x["measures"]["cs15"]["pass"]
    assert x["after_loss"][1] + x["after_win"][1] == 240
