"""Coordinate input preparation, solver selection, and evaluation."""

import importlib
import time

from src.csp.sessions import expand_sessions
from src.csp.domains import generate_domains
from src.data.validation import validate_timetable_input
from src.evaluation.validator import validate_timetable
from src.models.schedule import Timetable


def schedule_timetable(problem, algorithm="src.solvers.backtracking", time_limit=15, max_iterations=5000, seed=42):
    errors = validate_timetable_input(problem)
    if errors:
        return None, {"status": "Invalid Input", "errors": errors}

    sessions = expand_sessions(problem)
    domains = generate_domains(problem, sessions)
    if any(not domains.get(session.id) for session in sessions):
        return None, {"status": "No Solution Found", "reason": "Empty candidate domain"}

    module = importlib.import_module(algorithm)
    solve = getattr(module, "solve", None)
    if not callable(solve):
        return None, {"status": "Solver Unavailable"}

    started = time.perf_counter()
    timetable, metrics = solve(
        problem,
        time_limit=time_limit,
        max_iterations=max_iterations,
        seed=seed,
    )
    metrics = dict(metrics) if isinstance(metrics, dict) else {}
    metrics["runtime_seconds"] = time.perf_counter() - started
    if timetable is not None and not isinstance(timetable, Timetable):
        raise TypeError("Solver returned an invalid timetable object.")

    if timetable is None:
        metrics["status"] = metrics.get("status", "No Solution Found")
        return None, metrics

    validation = validate_timetable(problem, timetable)
    metrics["validation"] = validation
    metrics["hard_violations"] = validation["_hard_violations"]
    metrics["soft_penalty"] = validation["_soft_penalty"]
    metrics["total_cost"] = validation["_total_cost"]
    if validation["_hard_violations"]:
        metrics["status"] = "Invalid Solver Result"
        metrics["validation_errors"] = [
            f"{constraint_id}: {details['explanation']} "
            f"({details['violations']} violation(s))"
            for constraint_id, details in validation.items()
            if constraint_id.startswith("H") and details["violations"]
        ]
        if validation["assignment_errors"]:
            metrics["validation_errors"].append(
                f"Assignment validity: {validation['assignment_errors']} error(s)"
            )
        return None, metrics

    metrics["status"] = "Success"
    return timetable, metrics
