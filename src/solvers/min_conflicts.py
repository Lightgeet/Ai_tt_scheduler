"""Min-Conflicts local search with seeded random walk and plateau restarts."""

import random
import time

from src.csp.domains import generate_domains
from src.csp.sessions import expand_sessions
from src.evaluation.metrics import compute_metrics
from src.evaluation.validator import (
    calculate_soft_constraint_penalties,
    validate_timetable,
)
from src.models.schedule import Assignment, ScheduledSession, Timetable

RANDOM_WALK_PROBABILITY = 0.1
PLATEAU_RESTART_AFTER = 75


def _to_timetable(sessions, assignment_map):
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


def _overlap(first: Assignment, first_duration: int, second: Assignment, second_duration: int) -> bool:
    if first.day != second.day:
        return False
    first_end = first.start_period + first_duration - 1
    second_end = second.start_period + second_duration - 1
    return first.start_period <= second_end and second.start_period <= first_end


def _pair_conflicts(session, assignment, assignment_map):
    conflicts = 0
    for other_session, other_assignment in assignment_map.values():
        if other_session.id == session.id:
            continue
        if not _overlap(
            assignment,
            session.duration_slots,
            other_assignment,
            other_session.duration_slots,
        ):
            continue
        conflicts += int(session.group_id == other_session.group_id)
        conflicts += int(assignment.teacher_id == other_assignment.teacher_id)
        conflicts += int(assignment.room_id == other_assignment.room_id)
    return conflicts


def _teacher_load_overflow(problem, assignment_map):
    overflow = 0
    for teacher in problem.teachers:
        load = sum(
            session.duration_slots
            for session, assignment in assignment_map.values()
            if assignment.teacher_id == teacher.id
        )
        overflow += max(0, load - teacher.maximum_weekly_load)
    return overflow


def solve(problem, time_limit=15, max_iterations=5000, seed=42):
    """Search complete assignments; ties use the seeded RNG.

    The initial state picks one unary-valid domain value per session. At each
    step a most-conflicted variable is selected, then given its lowest-cost
    value. A 10% random walk and a random restart after 75 stagnant steps
    provide plateau escape.
    """
    started = time.perf_counter()
    rng = random.Random(seed)
    sessions = expand_sessions(problem)
    domains = generate_domains(problem, sessions)
    if any(not domains.get(session.id) for session in sessions):
        return None, {
            "status": "Unsatisfiable",
            "hard_violations": 0,
            "soft_penalty": 0,
            "total_cost": None,
            "iterations": 0,
            "search_effort": 0,
            "search_termination": "Empty Domain",
            "history": [],
        }

    assignment_map = {
        session.id: (session, rng.choice(domains[session.id]))
        for session in sessions
    }

    def evaluate_current():
        timetable = _to_timetable(sessions, assignment_map)
        validation = validate_timetable(problem, timetable)
        return timetable, validation

    current_timetable, current_validation = evaluate_current()
    current_hard = current_validation["_hard_violations"]
    current_soft = current_validation["_soft_penalty"]
    current_cost = 1000 * current_hard + current_soft
    best_cost = current_cost
    best_hard = current_hard
    best_map = dict(assignment_map)
    history = [{
        "iteration": 0,
        "hard_violations": current_hard,
        "soft_penalty": current_soft,
        "cost": current_cost,
    }]
    stagnant_iterations = 0
    iterations = 0
    terminal_status = "Iteration Limit Reached"

    while iterations < max_iterations:
        if time.perf_counter() - started >= time_limit:
            terminal_status = "Timeout"
            break
        if current_cost == 0:
            best_map = dict(assignment_map)
            best_cost = 0
            best_hard = 0
            terminal_status = "Target Cost Reached"
            break

        per_variable_conflicts = {
            session.id: _pair_conflicts(
                session,
                assignment_map[session.id][1],
                assignment_map,
            )
            for session in sessions
        }
        overloaded = {
            teacher.id
            for teacher in problem.teachers
            if sum(
                session.duration_slots
                for session, assignment in assignment_map.values()
                if assignment.teacher_id == teacher.id
            ) > teacher.maximum_weekly_load
        }
        for session in sessions:
            if assignment_map[session.id][1].teacher_id in overloaded:
                per_variable_conflicts[session.id] += 1

        conflicted = [
            session_id
            for session_id, conflicts in per_variable_conflicts.items()
            if conflicts > 0
        ]
        if conflicted:
            most_conflicts = max(
                per_variable_conflicts[session_id]
                for session_id in conflicted
            )
            conflicted = [
                session_id
                for session_id in conflicted
                if per_variable_conflicts[session_id] == most_conflicts
            ]
        else:
            conflicted = [session.id for session in sessions]

        if not conflicted:
            break

        selected_id = rng.choice(conflicted)
        session = assignment_map[selected_id][0]
        old_assignment = assignment_map[selected_id][1]
        old_pair_conflicts = per_variable_conflicts[selected_id]
        if old_assignment.teacher_id in overloaded:
            old_pair_conflicts -= 1
        old_load_overflow = _teacher_load_overflow(problem, assignment_map)

        scored_candidates = []
        for candidate in domains[selected_id]:
            if time.perf_counter() - started >= time_limit:
                terminal_status = "Timeout"
                break

            other_assignments = {
                key: value
                for key, value in assignment_map.items()
                if key != selected_id
            }
            new_pair_conflicts = _pair_conflicts(
                session,
                candidate,
                other_assignments,
            )
            assignment_map[selected_id] = (session, candidate)
            new_load_overflow = _teacher_load_overflow(problem, assignment_map)
            candidate_hard = (
                current_hard
                - old_pair_conflicts
                - old_load_overflow
                + new_pair_conflicts
                + new_load_overflow
            )
            candidate_timetable = _to_timetable(sessions, assignment_map)
            candidate_soft = sum(
                calculate_soft_constraint_penalties(problem, candidate_timetable).values()
            )
            candidate_cost = 1000 * candidate_hard + candidate_soft
            scored_candidates.append(
                (candidate_cost, candidate_hard, candidate_soft, candidate)
            )

        if terminal_status == "Timeout":
            assignment_map[selected_id] = (session, old_assignment)
            break
        if not scored_candidates:
            assignment_map[selected_id] = (session, old_assignment)
            break

        if rng.random() < RANDOM_WALK_PROBABILITY:
            eligible = [
                item for item in scored_candidates
                if current_hard != 0 or item[1] == 0
            ]
            selected = rng.choice(eligible or scored_candidates)
        else:
            lowest_cost = min(item[0] for item in scored_candidates)
            best_candidates = [
                item for item in scored_candidates
                if item[0] == lowest_cost
                and (current_hard != 0 or item[1] == 0)
            ]
            selected = rng.choice(best_candidates or scored_candidates)

        current_cost, current_hard, current_soft, selected_assignment = selected
        assignment_map[selected_id] = (session, selected_assignment)
        iterations += 1
        history.append({
            "iteration": iterations,
            "hard_violations": current_hard,
            "soft_penalty": current_soft,
            "cost": current_cost,
        })

        if current_cost < best_cost:
            best_cost = current_cost
            best_hard = current_hard
            best_map = dict(assignment_map)
            stagnant_iterations = 0
        else:
            stagnant_iterations += 1

        if stagnant_iterations >= PLATEAU_RESTART_AFTER:
            assignment_map = {
                item.id: (item, rng.choice(domains[item.id]))
                for item in sessions
            }
            current_timetable, current_validation = evaluate_current()
            current_hard = current_validation["_hard_violations"]
            current_soft = current_validation["_soft_penalty"]
            current_cost = 1000 * current_hard + current_soft
            history.append({
                "iteration": iterations,
                "hard_violations": current_hard,
                "soft_penalty": current_soft,
                "cost": current_cost,
            })
            if current_cost < best_cost:
                best_cost = current_cost
                best_hard = current_hard
                best_map = dict(assignment_map)
            stagnant_iterations = 0

    best_timetable = _to_timetable(sessions, best_map)
    elapsed = time.perf_counter() - started
    metrics = compute_metrics(
        problem,
        best_timetable,
        elapsed,
        iterations,
    )
    metrics["iterations"] = iterations
    metrics["search_effort"] = iterations
    metrics["search_termination"] = terminal_status
    metrics["history"] = history

    if metrics["hard_violations"] == 0:
        metrics["status"] = "Success"
        return best_timetable, metrics

    metrics["status"] = (
        "Internal Validation Failed"
        if best_hard == 0
        else terminal_status
    )
    return None, metrics


solve_timetable = solve
