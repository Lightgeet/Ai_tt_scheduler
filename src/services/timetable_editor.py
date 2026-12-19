"""Safe timetable move previews for the UI's manual-edit workflow."""

from dataclasses import replace

from src.evaluation.validator import validate_timetable
from src.models.entities import SchedulingProblem
from src.models.schedule import Timetable


def preview_session_move(
    problem: SchedulingProblem,
    timetable: Timetable,
    session_id: str,
    day: str,
    start_period: int,
):
    """Return a moved timetable and validation results without mutating input."""
    matching_indexes = [
        index
        for index, session in enumerate(timetable.sessions)
        if session.session_id == session_id
    ]
    if not matching_indexes:
        raise ValueError(f"Unknown scheduled session: {session_id}")
    if len(matching_indexes) > 1:
        raise ValueError(f"Session ID is not unique: {session_id}")

    index = matching_indexes[0]
    sessions = list(timetable.sessions)
    session = sessions[index]
    moved_assignment = replace(
        session.assignment,
        day=day,
        start_period=start_period,
    )
    sessions[index] = replace(session, assignment=moved_assignment)
    candidate = Timetable(sessions)
    return candidate, validate_timetable(problem, candidate)


def apply_session_move(
    problem: SchedulingProblem,
    timetable: Timetable,
    session_id: str,
    day: str,
    start_period: int,
):
    """Return an updated timetable only when the proposed move is valid."""
    candidate, validation = preview_session_move(
        problem,
        timetable,
        session_id,
        day,
        start_period,
    )
    if validation["_hard_violations"]:
        return None, validation
    return candidate, validation
