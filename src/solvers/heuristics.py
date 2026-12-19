"""Heuristic backtracking using MRV, Degree, LCV, and Forward Checking."""

from collections import defaultdict
import time

from src.csp.domains import generate_domains
from src.csp.sessions import expand_sessions
from src.evaluation.metrics import compute_metrics
from src.models.schedule import ScheduledSession, Timetable


def _build_timetable(sessions, assignment_map):
    return Timetable([
        ScheduledSession(
            session_id=session.id,
            group_id=session.group_id,
            subject_id=session.subject_id,
            duration_slots=session.duration_slots,
            assignment=assignment_map[session.id][1],
        )
        for session in sessions
    ])


def _build_domain_index(session, domain):
    by_slot = defaultdict(set)
    by_teacher_slot = defaultdict(set)
    by_room_slot = defaultdict(set)
    for candidate_index, candidate in enumerate(domain):
        for period in range(
            candidate.start_period,
            candidate.start_period + session.duration_slots,
        ):
            slot = (candidate.day, period)
            by_slot[slot].add(candidate_index)
            by_teacher_slot[(*slot, candidate.teacher_id)].add(candidate_index)
            by_room_slot[(*slot, candidate.room_id)].add(candidate_index)
    return by_slot, by_teacher_slot, by_room_slot


def solve(problem, time_limit=15, max_iterations=5000, seed=42):
    """Run backtracking with MRV/degree variable choice, LCV, and forward checking."""
    del seed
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
    occupied_groups = set()
    occupied_teachers = set()
    occupied_rooms = set()
    teacher_loads = {teacher.id: 0 for teacher in problem.teachers}
    teacher_limits = {
        teacher.id: teacher.maximum_weekly_load
        for teacher in problem.teachers
    }
    domain_indexes = {
        session.id: _build_domain_index(session, domains[session.id])
        for session in sessions
    }

    neighbor_ids = {}
    for session in sessions:
        own_teachers = {
            candidate.teacher_id for candidate in domains[session.id]
        }
        own_rooms = {
            candidate.room_id for candidate in domains[session.id]
        }
        neighbor_ids[session.id] = {
            other.id
            for other in sessions
            if other.id != session.id
            and (
                other.group_id == session.group_id
                or bool(
                    own_teachers
                    & {
                        candidate.teacher_id
                        for candidate in domains[other.id]
                    }
                )
                or bool(
                    own_rooms
                    & {
                        candidate.room_id
                        for candidate in domains[other.id]
                    }
                )
            )
        }

    def candidate_is_legal(session, candidate):
        periods = range(
            candidate.start_period,
            candidate.start_period + session.duration_slots,
        )
        for period in periods:
            slot = (candidate.day, period)
            if (
                (session.group_id, *slot) in occupied_groups
                or (candidate.teacher_id, *slot) in occupied_teachers
                or (candidate.room_id, *slot) in occupied_rooms
            ):
                return False
        return (
            teacher_loads.get(candidate.teacher_id, 0)
            + session.duration_slots
            <= teacher_limits.get(candidate.teacher_id, -1)
        )

    def reserve(session, candidate):
        for period in range(
            candidate.start_period,
            candidate.start_period + session.duration_slots,
        ):
            slot = (candidate.day, period)
            occupied_groups.add((session.group_id, *slot))
            occupied_teachers.add((candidate.teacher_id, *slot))
            occupied_rooms.add((candidate.room_id, *slot))
        teacher_loads[candidate.teacher_id] += session.duration_slots

    def release(session, candidate):
        for period in range(
            candidate.start_period,
            candidate.start_period + session.duration_slots,
        ):
            slot = (candidate.day, period)
            occupied_groups.remove((session.group_id, *slot))
            occupied_teachers.remove((candidate.teacher_id, *slot))
            occupied_rooms.remove((candidate.room_id, *slot))
        teacher_loads[candidate.teacher_id] -= session.duration_slots

    def available_candidates(session):
        return [
            candidate
            for candidate in domains[session.id]
            if candidate_is_legal(session, candidate)
        ]

    def degree(session, remaining_ids):
        return len(neighbor_ids[session.id] & remaining_ids)

    def lcv_score(session, candidate, remaining):
        eliminated = 0
        occupied = range(
            candidate.start_period,
            candidate.start_period + session.duration_slots,
        )
        for other in remaining:
            if other.id == session.id:
                continue
            by_slot, by_teacher_slot, by_room_slot = domain_indexes[other.id]
            removed = set()
            for period in occupied:
                slot = (candidate.day, period)
                if session.group_id == other.group_id:
                    removed.update(by_slot.get(slot, ()))
                removed.update(
                    by_teacher_slot.get(
                        (*slot, candidate.teacher_id),
                        (),
                    )
                )
                removed.update(
                    by_room_slot.get(
                        (*slot, candidate.room_id),
                        (),
                    )
                )
            eliminated += len(removed)
        return eliminated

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

        remaining = [
            session for session in sessions
            if session.id not in assignment_map
        ]
        remaining_ids = {session.id for session in remaining}
        session = min(
            remaining,
            key=lambda item: (
                len(available_candidates(item)),
                -degree(item, remaining_ids),
            ),
        )
        nodes += 1

        candidates = sorted(
            available_candidates(session),
            key=lambda candidate: lcv_score(session, candidate, remaining),
        )
        for candidate in candidates:
            if not candidate_is_legal(session, candidate):
                continue
            assignment_map[session.id] = (session, candidate)
            reserve(session, candidate)

            forward_ok = all(
                available_candidates(other)
                for other in remaining
                if other.id != session.id
            )
            if forward_ok and search():
                return True

            release(session, candidate)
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

    timetable = _build_timetable(sessions, assignment_map)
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
