"""Min-Conflicts local-search solver."""

import random
import time

from src.csp.domains import generate_domains
from src.csp.sessions import expand_sessions
from src.models.schedule import ScheduledSession, Timetable
from src.solvers.backtracking import assignments_conflict


def solve(problem, time_limit=15, max_iterations=5000, seed=42):
    started = time.perf_counter()
    rng = random.Random(seed)
    sessions = expand_sessions(problem)
    domains = generate_domains(problem, sessions)
    if any(not domains.get(session.id) for session in sessions):
        return None, {"hard_violations": 0, "soft_penalty": 0, "iterations": 0}

    assignment_map = {}
    for session in sessions:
        candidate = rng.choice(domains[session.id])
        assignment_map[session.id] = (session, candidate)

    def conflict_count(session_id):
        session, candidate = assignment_map[session_id]
        count = 0
        for other_id, (other, other_candidate) in assignment_map.items():
            if other_id == session_id:
                continue
            if candidate.day == other_candidate.day:
                overlap = (
                    candidate.start_period
                    <= other_candidate.start_period + other.duration_slots - 1
                    and other_candidate.start_period
                    <= candidate.start_period + session.duration_slots - 1
                )
                if overlap:
                    if session.group_id == other.group_id:
                        count += 1
                    if candidate.teacher_id == other_candidate.teacher_id:
                        count += 1
                    if candidate.room_id == other_candidate.room_id:
                        count += 1
        return count

    iterations = 0
    while iterations < max_iterations:
        if time.perf_counter() - started >= time_limit:
            break
        conflicted = [
            session_id
            for session_id in assignment_map
            if conflict_count(session_id) > 0
        ]
        if not conflicted:
            scheduled = [
                ScheduledSession(
                    session_id=session.id,
                    group_id=session.group_id,
                    subject_id=session.subject_id,
                    duration_slots=session.duration_slots,
                    assignment=assignment_map[session.id][1],
                )
                for session in sessions
            ]
            return Timetable(scheduled), {
                "hard_violations": 0,
                "soft_penalty": 0,
                "iterations": iterations,
            }

        session_id = rng.choice(conflicted)
        session = assignment_map[session_id][0]
        best_candidates = []
        best_count = 10**9
        for candidate in domains[session_id]:
            assignment_map[session_id] = (session, candidate)
            count = conflict_count(session_id)
            if count < best_count:
                best_count = count
                best_candidates = [candidate]
            elif count == best_count:
                best_candidates.append(candidate)
        assignment_map[session_id] = (
            session,
            rng.choice(best_candidates) if best_candidates else assignment_map[session_id][1],
        )
        iterations += 1

    return None, {
        "hard_violations": 0,
        "soft_penalty": 0,
        "iterations": iterations,
    }


solve_timetable = solve
