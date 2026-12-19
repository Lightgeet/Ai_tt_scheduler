"""Tests for solver correctness and expected behavior."""

import pytest

from src.csp.sessions import expand_sessions
from src.data.loaders import load_timetable_csv
from src.evaluation.validator import validate_timetable
from src.solvers import backtracking, heuristics, min_conflicts


def test_fixture_backtracking_returns_valid_timetable():
    problem = load_timetable_csv("tests/fixtures/test_input.csv")
    timetable, metrics = backtracking.solve(
        problem,
        time_limit=5,
        max_iterations=5000,
        seed=42,
    )

    assert timetable is not None
    assert len(timetable.sessions) == len(expand_sessions(problem))
    result = validate_timetable(problem, timetable)
    assert result["_hard_violations"] == 0
    assert metrics["hard_violations"] == 0


@pytest.mark.parametrize(
    "solver",
    [heuristics.solve, min_conflicts.solve],
    ids=["heuristic-backtracking", "min-conflicts"],
)
def test_mandatory_solver_returns_verified_result(solver):
    problem = load_timetable_csv("tests/fixtures/test_input.csv")
    timetable, metrics = solver(
        problem,
        time_limit=5,
        max_iterations=1000,
        seed=42,
    )

    assert timetable is not None
    assert metrics["status"] == "Success"
    assert metrics["hard_violations"] == 0
    assert metrics["total_cost"] == metrics["soft_penalty"]
    assert validate_timetable(problem, timetable)["_hard_violations"] == 0


def test_min_conflicts_is_reproducible_and_records_cost_history():
    problem = load_timetable_csv("tests/fixtures/test_input.csv")
    _, first = min_conflicts.solve(
        problem,
        time_limit=5,
        max_iterations=500,
        seed=123,
    )
    _, second = min_conflicts.solve(
        problem,
        time_limit=5,
        max_iterations=500,
        seed=123,
    )

    assert first["history"] == second["history"]
    assert first["history"][0]["iteration"] == 0
    assert all("cost" in item for item in first["history"])


@pytest.mark.parametrize("solver", [backtracking.solve, heuristics.solve])
def test_backtracking_reports_search_limits(solver):
    problem = load_timetable_csv("tests/fixtures/test_input.csv")

    timetable, metrics = solver(
        problem,
        time_limit=0,
        max_iterations=5000,
    )

    assert timetable is None
    assert metrics["status"] == "Timeout"


def test_expand_sessions_has_string_ids():
    problem = load_timetable_csv("tests/fixtures/test_input.csv")
    sessions = expand_sessions(problem)

    assert sessions
    assert all(isinstance(session.id, str) for session in sessions)
    assert sessions[0].id == "C01_MAT101_S1"
