"""Our drafts across all games."""

from flexreview.drafts import data, judge, tail

CHECKS = {"role": {"weight": -0.15, "often": 0.16}, "front line": {"weight": -0.06, "often": 0.2}}


def page(n, tank=True, role=True, mastery=(20000, None)):
    return {"id": n, "draft": {"checks": [{"label": "Role", "good": role}, {"label": "Front line", "good": tank}], "ours": [{"mastery": m} for m in mastery]}}


def test_the_chances_add_up():
    more, fewer = tail(3, 10, 0.3)
    assert abs(more + fewer - 1 - 120 * 0.3**3 * 0.7**7) < 1e-9 and tail(0, 5, 0.2)[0] > 0.999


def test_only_a_clear_gap_is_marked():
    assert judge(25, 120, 0.2) == 0 and judge(45, 120, 0.2) == -1 and judge(8, 120, 0.2) == 1


def test_counts_and_order():
    d = data([page(i, tank=i > 30, role=True, mastery=(9999, 50000) if i == 5 else (20000, None)) for i in range(1, 61)] + [page(61, mastery=(None,))], CHECKS, 10000)
    assert [c["title"] for c in d["checks"]] == ["No tank", "Someone outside their champion's usual roles"]  # what costs the most beyond the usual is first
    tank = d["checks"][0]
    assert (tank["count"], tank["games"], tank["way"], tank["latest"], tank["points"]) == (30, 61, -1, [30, 29, 28], 1.5) and "extra" not in tank
    assert d["checks"][1]["way"] == 1 and d["new"] == {"count": 1, "games": 60, "under": 10000}


def test_nothing_without_checks():
    assert data([page(1)], {}, 10000) is None and data([], CHECKS, 10000) is None
