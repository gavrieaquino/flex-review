"""Checks on how saved results are laid out for MLflow. MLflow itself isn't needed."""

from flexreview.research.runs import leaves, mark, split


def test_single_values_keep_their_path_and_lists_stay_in_the_file():
    got = leaves({"games": 5, "pass": False, "groups": {"high %": {"miss": 1.5, "deep": {"er": 1}}}, "list": [1, 2], "none": None})
    assert got == {"games": 5, "pass": False, "groups/high _/miss": 1.5}


def test_yes_or_no_is_not_a_number():
    assert split({"games": 5, "pass": True, "use": "network"}) == ({"games": 5.0}, {"pass": "True", "use": "network"})


def test_line_endings_do_not_make_a_result_new():
    assert mark(b"{\r\n}") == mark(b"{\n}") != mark(b"{}")
