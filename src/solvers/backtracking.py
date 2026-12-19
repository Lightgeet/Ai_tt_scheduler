"""Baseline backtracking search solver."""

import time

from src.csp.domains import generate_domains
from src.csp.sessions import expand_sessions
from src.evaluation.metrics import compute_metrics
from src.models.schedule import Assignment, ScheduledSession, Timetable


def _overlap(first: Assignment, first_duration: int, second: Assignment, second_duration: int) -> bool:
    if first.day != second.day:
        return False
    first_end = first.start_period + first_duration - 1
    second_end = second.start_period + second_duration - 1
    return first.start_period <= second_end and second.start_period <= first_end


def assignments_conflict(problem, session, candidate, assignment_map, sessions_by_id=None) -> bool:
    for assigned_session, assigned_candidate in assignment_map.values():
        if not _overlap(
            candidate,
            session.duration_slots,
            assigned_candidate,
            assigned_session.duration_slots,
        ):
            continue
        if session.group_id == assigned_session.group_id:
            return True
        if candidate.teacher_id == assigned_candidate.teacher_id:
            return True
        if candidate.room_id == assigned_candidate.room_id:
            return True
    return False


def teacher_load_exceeded(problem, session, candidate, assignment_map) -> bool:
    teacher = next(
        (item for item in problem.teachers if item.id == candidate.teacher_id),
        None,
    )
    if teacher is None:
        return True
    current_load = sum(
        assigned_session.duration_slots
        for assigned_session, assigned_candidate in assignment_map.values()
        if assigned_candidate.teacher_id == candidate.teacher_id
    )
    return current_load + session.duration_slots > teacher.maximum_weekly_load


def solve(problem, time_limit=15, max_iterations=5000, seed=42):
    """Run plain recursive backtracking."""
    started = time.perf_counter()
    sessions = expand_sessions(problem)
    domains = generate_domains(problem, sessions)
    if any(not domains.get(session.id) for session in sessions):
        return None, {
            "status": "Unsatisfiable",
            "hard_violations": 0,
            "soft_penalty": 0,
            "total_cost": None,
            "nodes_expanded": 0,
            "search_effort": 0,
        }

    assignment_map = {}
    nodes = 0
    stop_reason = None

    def search():
        nonlocal nodes, stop_reason
        if len(assignment_map) == len(sessions):
            return True
        if time.perf_counter() - started >= time_limit:
            stop_reason = "Timeout"
            return False
        if nodes >= max_iterations:
            stop_reason = "Search Limit Reached"
            return False

        remaining = [session for session in sessions if session.id not in assignment_map]
        session = remaining[0]
        nodes += 1

        for candidate in domains.get(session.id, []):
            if assignments_conflict(problem, session, candidate, assignment_map):
                continue
            if teacher_load_exceeded(problem, session, candidate, assignment_map):
                continue

            assignment_map[session.id] = (session, candidate)
            if search():
                return True
            del assignment_map[session.id]
            if stop_reason is not None:
                return False
        return False

    if not search():
        metrics = compute_metrics(
            problem,
            None,
            time.perf_counter() - started,
            nodes,
        )
        metrics["status"] = stop_reason or "Unsatisfiable"
        metrics["nodes_expanded"] = nodes
        return None, metrics

    scheduled = []
    for session in sessions:
        _, assignment = assignment_map[session.id]
        scheduled.append(
            ScheduledSession(
                session_id=session.id,
                group_id=session.group_id,
                subject_id=session.subject_id,
                duration_slots=session.duration_slots,
                assignment=assignment,
            )
        )
    timetable = Timetable(scheduled)
    metrics = compute_metrics(
        problem,
        timetable,
        time.perf_counter() - started,
        nodes,
    )
    metrics["nodes_expanded"] = nodes
    if metrics["hard_violations"]:
        metrics["status"] = "Internal Validation Failed"
        return None, metrics
    return timetable, metrics


solve_timetable = solve
