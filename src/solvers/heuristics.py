"""Heuristic backtracking with MRV, degree, and forward checking."""

import time

from src.csp.domains import generate_domains
from src.csp.sessions import expand_sessions
from src.models.schedule import ScheduledSession, Timetable
from src.solvers.backtracking import assignments_conflict


def solve(problem, time_limit=15, max_iterations=5000, seed=42):
    del seed
    started = time.perf_counter()
    sessions = expand_sessions(problem)
    domains = generate_domains(problem, sessions)
    if any(not domains.get(session.id) for session in sessions):
        return None, {"hard_violations": 0, "soft_penalty": 0, "nodes_expanded": 0}

    assignment_map = {}
    nodes = 0

    def available_count(session):
        count = 0
        for candidate in domains.get(session.id, []):
            if not assignments_conflict(problem, session, candidate, assignment_map, {}):
                count += 1
        return count

    def degree(session):
        return sum(
            other.group_id == session.group_id
            or bool(
                set(
                    candidate.teacher_id
                    for candidate in domains.get(session.id, [])
                )
                & set(
                    candidate.teacher_id
                    for candidate in domains.get(other.id, [])
                )
            )
            for other in sessions
            if other.id != session.id
        )

    def search():
        nonlocal nodes
        if time.perf_counter() - started >= time_limit or nodes >= max_iterations:
            return False
        if len(assignment_map) == len(sessions):
            return True

        remaining = [session for session in sessions if session.id not in assignment_map]
        session = min(remaining, key=lambda item: (available_count(item), -degree(item)))
        nodes += 1

        candidates = domains.get(session.id, [])
        candidates = sorted(
            candidates,
            key=lambda candidate: sum(
                1
                for other in remaining
                if other.id != session.id
                and any(
                    candidate.day == future.day
                    and candidate.start_period == future.start_period
                    and candidate.room_id == future.room_id
                    for future in domains.get(other.id, [])
                )
            ),
        )

        for candidate in candidates:
            if assignments_conflict(problem, session, candidate, assignment_map, {}):
                continue

            teacher_load = sum(
                assigned_session.duration_slots
                for assigned_session, assigned_candidate in assignment_map.values()
                if assigned_candidate.teacher_id == candidate.teacher_id
            )
            teacher = next((item for item in problem.teachers if item.id == candidate.teacher_id), None)
            if teacher is not None and teacher_load + session.duration_slots > teacher.maximum_weekly_load:
                continue

            assignment_map[session.id] = (session, candidate)

            forward_ok = True
            for other in remaining:
                if other.id == session.id:
                    continue
                if not any(
                    not assignments_conflict(problem, other, future, assignment_map, {})
                    for future in domains.get(other.id, [])
                ):
                    forward_ok = False
                    break
            if forward_ok and search():
                return True
            del assignment_map[session.id]
        return False

    if not search():
        return None, {"hard_violations": 0, "soft_penalty": 0, "nodes_expanded": nodes}

    scheduled = []
    for session in sessions:
        _, assignment = assignment_map[session.id]
        scheduled.append(ScheduledSession(
            session_id=session.id,
            group_id=session.group_id,
            subject_id=session.subject_id,
            duration_slots=session.duration_slots,
            assignment=assignment,
        ))
    return Timetable(scheduled), {
        "hard_violations": 0,
        "soft_penalty": 0,
        "nodes_expanded": nodes,
    }


solve_timetable = solve
