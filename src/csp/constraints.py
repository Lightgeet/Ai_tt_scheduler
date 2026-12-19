"""Hard and soft timetable constraints."""

from src.models.entities import SchedulingProblem
from src.models.schedule import Timetable


def occupied_periods(start_period: int, duration_slots: int) -> set[int]:
    return set(range(start_period, start_period + duration_slots))


def sessions_overlap(session_a, session_b) -> bool:
    """Return whether two scheduled sessions occupy the same time."""
    assignment_a = session_a.assignment
    assignment_b = session_b.assignment
    if assignment_a.day != assignment_b.day:
        return False
    periods_a = occupied_periods(
        assignment_a.start_period, session_a.duration_slots
    )
    periods_b = occupied_periods(
        assignment_b.start_period, session_b.duration_slots
    )
    return bool(periods_a & periods_b)


def count_hard_violations(problem: SchedulingProblem, timetable: Timetable) -> int:
    """Return the hard violation total from the independent validator."""
    from src.evaluation.validator import validate_timetable

    return validate_timetable(problem, timetable)["_hard_violations"]


def calculate_soft_penalty(problem: SchedulingProblem, timetable: Timetable) -> int:
    """Calculate a deterministic soft-constraint penalty."""
    from src.evaluation.validator import validate_timetable

    return validate_timetable(problem, timetable)["_soft_penalty"]
