"""Tests for solver correctness and expected behavior."""

from src.csp.sessions import expand_sessions
from src.data.loaders import load_timetable_csv
from src.evaluation.validator import validate_timetable
from src.solvers.backtracking import solve


def test_fixture_backtracking_returns_valid_timetable():
    problem = load_timetable_csv("tests/fixtures/test_input.csv")
    timetable, metrics = solve(problem, time_limit=5, max_iterations=5000, seed=42)

    assert timetable is not None
    assert len(timetable.sessions) == len(expand_sessions(problem))
    result = validate_timetable(problem, timetable)
    assert result["_hard_violations"] == 0
    assert metrics["hard_violations"] == 0


def test_expand_sessions_has_string_ids():
    problem = load_timetable_csv("tests/fixtures/test_input.csv")
    sessions = expand_sessions(problem)

    assert sessions
    assert all(isinstance(session.id, str) for session in sessions)
    assert sessions[0].id == "C01_MAT101_S1"
