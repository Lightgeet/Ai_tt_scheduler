"""Simulated annealing optimization solver."""

import math
import random
import time

from src.csp.domains import generate_domains
from src.csp.sessions import expand_sessions
from src.csp.constraints import count_hard_violations
from src.models.schedule import ScheduledSession, Timetable


def solve(problem, time_limit=15, max_iterations=5000, seed=42):
    started = time.perf_counter()
    rng = random.Random(seed)
    sessions = expand_sessions(problem)
    domains = generate_domains(problem, sessions)
    if any(not domains.get(session.id) for session in sessions):
        return None, {"hard_violations": 0, "soft_penalty": 0, "iterations": 0}

    assignment_map = {
        session.id: rng.choice(domains[session.id])
        for session in sessions
    }

    def timetable_from_map():
        return Timetable([
            ScheduledSession(
                session_id=session.id,
                group_id=session.group_id,
                subject_id=session.subject_id,
                duration_slots=session.duration_slots,
                assignment=assignment_map[session.id],
            )
            for session in sessions
        ])

    current = timetable_from_map()
    current_cost = count_hard_violations(problem, current)

    for iteration in range(max_iterations):
        if time.perf_counter() - started >= time_limit:
            break
        if current_cost == 0:
            return current, {
                "hard_violations": 0,
                "soft_penalty": 0,
                "iterations": iteration,
            }

        session = rng.choice(sessions)
        old = assignment_map[session.id]
        new = rng.choice(domains[session.id])
        assignment_map[session.id] = new
        candidate = timetable_from_map()
        candidate_cost = count_hard_violations(problem, candidate)
        temperature = max(0.01, 1.0 - (iteration / max_iterations))
        accept = candidate_cost <= current_cost
        if not accept:
            accept = rng.random() < math.exp(-(candidate_cost - current_cost) / temperature)
        if accept:
            current = candidate
            current_cost = candidate_cost
        else:
            assignment_map[session.id] = old

    if current_cost == 0:
        return current, {
            "hard_violations": 0,
            "soft_penalty": 0,
            "iterations": iteration if "iteration" in locals() else 0,
        }
    return None, {
        "hard_violations": current_cost,
        "soft_penalty": 0,
        "iterations": iteration if "iteration" in locals() else 0,
    }


solve_timetable = solve
