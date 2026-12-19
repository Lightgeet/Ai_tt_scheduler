from dataclasses import replace

import pytest

from src.evaluation.validator import validate_timetable
from src.models.entities import (
    Room,
    SchedulingProblem,
    StudentGroup,
    Subject,
    SubjectRequirement,
    Teacher,
    TimeStructure,
)
from src.models.schedule import Assignment, ScheduledSession, Timetable
from src.services.scheduler import schedule_timetable
from src.services.timetable_editor import apply_session_move


@pytest.fixture
def problem():
    return SchedulingProblem(
        subjects=[
            Subject("MAT101", "Mathematics", "theory"),
            Subject("LAB101", "Computing Lab", "lab"),
        ],
        teachers=[
            Teacher("T1", "Teacher One", ["MAT101"], [], 6),
            Teacher("T2", "Teacher Two", ["LAB101"], [], 6),
        ],
        student_groups=[
            StudentGroup(
                "C1",
                "Class One",
                20,
                [
                    SubjectRequirement("MAT101", 1, 1),
                    SubjectRequirement("LAB101", 1, 2),
                ],
                [5],
            )
        ],
        rooms=[
            Room("R1", "Classroom", 30, "classroom"),
            Room("R2", "Lab", 30, "lab"),
        ],
        time_structure=TimeStructure(
            ["Monday", "Tuesday"],
            6,
            [4],
        ),
    )


@pytest.fixture
def timetable():
    return Timetable([
        ScheduledSession(
            "C1_MAT101_S1",
            "C1",
            "MAT101",
            1,
            Assignment("C1_MAT101_S1", "T1", "Monday", 1, "R1"),
        ),
        ScheduledSession(
            "C1_LAB101_S1",
            "C1",
            "LAB101",
            2,
            Assignment("C1_LAB101_S1", "T2", "Tuesday", 1, "R2"),
        ),
    ])


def _replace_session(timetable, index, **changes):
    sessions = list(timetable.sessions)
    sessions[index] = replace(sessions[index], **changes)
    return Timetable(sessions)


def _replace_assignment(timetable, index, **changes):
    session = timetable.sessions[index]
    return _replace_session(
        timetable,
        index,
        assignment=replace(session.assignment, **changes),
    )


@pytest.mark.parametrize(
    ("index", "assignment_changes", "constraint"),
    [
        (1, {"teacher_id": "T1", "day": "Monday"}, "H1"),
        (1, {"day": "Monday"}, "H2"),
        (1, {"day": "Monday", "room_id": "R1"}, "H3"),
    ],
)
def test_detects_double_booking(problem, timetable, index, assignment_changes, constraint):
    bad_timetable = _replace_assignment(timetable, index, start_period=1, **assignment_changes)

    assert validate_timetable(problem, bad_timetable)[constraint]["violations"] > 0


def test_detects_room_capacity_violation(problem, timetable):
    problem.rooms[0].capacity = 10

    assert validate_timetable(problem, timetable)["H4"]["violations"] == 1


def test_detects_room_type_violation(problem, timetable):
    bad_timetable = _replace_assignment(timetable, 0, room_id="R2")

    assert validate_timetable(problem, bad_timetable)["H5"]["violations"] == 1


def test_detects_unqualified_and_unknown_teachers(problem, timetable):
    unqualified = _replace_assignment(timetable, 0, teacher_id="T2")
    unknown = _replace_assignment(timetable, 0, teacher_id="MISSING")

    assert validate_timetable(problem, unqualified)["H6"]["violations"] > 0
    assert validate_timetable(problem, unknown)["H6"]["violations"] > 0


def test_detects_teacher_unavailability(problem, timetable):
    problem.teachers[0].unavailable_slots = ["Monday_P1"]

    assert validate_timetable(problem, timetable)["H6"]["violations"] == 1


@pytest.mark.parametrize(
    "bad_timetable",
    [
        Timetable([]),
        Timetable([
            ScheduledSession(
                "C1_MAT101_S1",
                "C1",
                "MAT101",
                2,
                Assignment("C1_MAT101_S1", "T1", "Monday", 1, "R1"),
            ),
            ScheduledSession(
                "C1_LAB101_S1",
                "C1",
                "LAB101",
                2,
                Assignment("C1_LAB101_S1", "T2", "Tuesday", 1, "R2"),
            ),
        ]),
    ],
)
def test_detects_missing_or_wrong_duration_requirements(problem, bad_timetable):
    assert validate_timetable(problem, bad_timetable)["H7"]["violations"] > 0


def test_detects_teacher_load_overflow(problem, timetable):
    problem.teachers[0].maximum_weekly_load = 1
    extra = ScheduledSession(
        "C1_MAT101_S2",
        "C1",
        "MAT101",
        1,
        Assignment("C1_MAT101_S2", "T1", "Monday", 2, "R1"),
    )
    bad_timetable = Timetable([*timetable.sessions, extra])

    assert validate_timetable(problem, bad_timetable)["H8"]["violations"] == 1


def test_detects_lunch_break_conflict(problem, timetable):
    bad_timetable = _replace_assignment(timetable, 0, start_period=5)

    assert validate_timetable(problem, bad_timetable)["H9"]["violations"] == 1


def test_rejects_invalid_assignment_references_and_periods(problem, timetable):
    bad_timetable = _replace_assignment(
        timetable,
        0,
        day="Sunday",
        start_period=7,
    )
    result = validate_timetable(problem, bad_timetable)

    assert result["assignment_errors"] >= 2
    assert result["_hard_violations"] > 0


def test_calculates_soft_penalties(problem, timetable):
    problem.student_groups[0].subject_requirements[0].weekly_sessions = 2
    extra = ScheduledSession(
        "C1_MAT101_S2",
        "C1",
        "MAT101",
        1,
        Assignment("C1_MAT101_S2", "T1", "Monday", 3, "R1"),
    )
    result = validate_timetable(
        problem,
        Timetable([*timetable.sessions, extra]),
    )

    assert result["S1"] == 1
    assert result["S2"] == 1
    assert result["S4"] == 2
    assert result["_soft_penalty"] == sum(result[f"S{i}"] for i in range(1, 6))


def test_calculates_consecutive_teacher_lecture_penalty(problem, timetable):
    extra = [
        ScheduledSession(
            f"C1_MAT101_EXTRA_{period}",
            "C1",
            "MAT101",
            1,
            Assignment(f"C1_MAT101_EXTRA_{period}", "T1", "Monday", period, "R1"),
        )
        for period in (2, 3)
    ]
    result = validate_timetable(
        problem,
        Timetable([*timetable.sessions, *extra]),
    )

    assert result["S5"] == 1


def test_scheduler_rejects_invalid_solver_output(problem, timetable, monkeypatch):
    invalid_timetable = _replace_assignment(
        timetable,
        0,
        teacher_id="MISSING",
    )

    def fake_solver(*args, **kwargs):
        return invalid_timetable, {"hard_violations": 0, "soft_penalty": 0}

    monkeypatch.setattr("src.solvers.backtracking.solve", fake_solver)
    result, metrics = schedule_timetable(problem)

    assert result is None
    assert metrics["status"] == "Invalid Solver Result"
    assert metrics["hard_violations"] > 0
    assert metrics["validation_errors"]


def test_manual_move_applies_only_when_hard_constraints_pass(problem, timetable):
    moved, validation = apply_session_move(
        problem,
        timetable,
        "C1_MAT101_S1",
        "Monday",
        2,
    )

    assert moved is not None
    assert moved.sessions[0].assignment.start_period == 2
    assert timetable.sessions[0].assignment.start_period == 1
    assert validation["_hard_violations"] == 0


def test_manual_move_rejects_group_conflict(problem, timetable):
    moved, validation = apply_session_move(
        problem,
        timetable,
        "C1_MAT101_S1",
        "Tuesday",
        1,
    )

    assert moved is None
    assert validation["H2"]["violations"] > 0
