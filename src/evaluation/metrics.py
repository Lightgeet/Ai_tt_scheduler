"""Metrics for solution quality, runtime, and search effort."""

from src.csp.constraints import calculate_soft_penalty as constraint_soft_penalty
from src.csp.constraints import count_hard_violations


def calculate_hard_violations(problem, timetable) -> int:
    return count_hard_violations(problem, timetable)


def calculate_soft_penalty(problem, timetable) -> int:
    return constraint_soft_penalty(problem, timetable)


def compute_metrics(problem, timetable, runtime_seconds=0.0, search_effort=0):
    if timetable is None:
        return {
            "status": "No Solution Found",
            "runtime_seconds": runtime_seconds,
            "hard_violations": 0,
            "soft_penalty": 0,
            "total_cost": None,
            "search_effort": search_effort,
        }
    from src.evaluation.validator import validate_timetable

    validation = validate_timetable(problem, timetable)
    hard_violations = validation["_hard_violations"]
    soft_penalty = validation["_soft_penalty"]
    return {
        "status": "Success" if hard_violations == 0 else "Invalid Solver Result",
        "runtime_seconds": runtime_seconds,
        "hard_violations": hard_violations,
        "soft_penalty": soft_penalty,
        "total_cost": validation["_total_cost"],
        "search_effort": search_effort,
        "validation": validation,
    }
