"""Independent timetable constraint validation and soft scoring."""

from src.models.entities import SchedulingProblem
from src.models.schedule import Timetable


def _periods(start_period: int, duration_slots: int) -> set[int]:
    return set(range(start_period, start_period + duration_slots))


def _overlap(first, second) -> bool:
    if first.assignment.day != second.assignment.day:
        return False
    return bool(
        _periods(first.assignment.start_period, first.duration_slots)
        & _periods(second.assignment.start_period, second.duration_slots)
    )


def calculate_soft_constraint_penalties(
    problem: SchedulingProblem,
    timetable: Timetable,
) -> dict[str, int]:
    scores = {f"S{index}": 0 for index in range(1, 6)}

    for group in problem.student_groups:
        group_sessions = [
            session for session in timetable.sessions
            if session.group_id == group.id
        ]
        periods_by_day: dict[str, set[int]] = {}
        for session in group_sessions:
            assignment = session.assignment
            periods_by_day.setdefault(assignment.day, set()).update(
                _periods(assignment.start_period, session.duration_slots)
            )

        non_teaching_periods = (
            set(problem.time_structure.break_periods)
            | set(group.lunch_break_periods)
        )
        for occupied in periods_by_day.values():
            if occupied:
                scores["S1"] += len(
                    (
                        set(range(min(occupied), max(occupied) + 1))
                        - occupied
                        - non_teaching_periods
                    )
                )

        requirements = {
            requirement.subject_id: requirement
            for requirement in group.subject_requirements
        }
        subjects_by_id = {subject.id: subject for subject in problem.subjects}
        for subject_id, requirement in requirements.items():
            subject = subjects_by_id.get(subject_id)
            if subject is not None and subject.subject_type.strip().lower() == "lab":
                continue
            subject_sessions = [
                session for session in group_sessions
                if session.subject_id == subject_id
            ]
            day_counts: dict[str, int] = {}
            for session in subject_sessions:
                day = session.assignment.day
                day_counts[day] = day_counts.get(day, 0) + 1
            scores["S2"] += max(
                0,
                requirement.weekly_sessions - len(day_counts),
            )

    # A lab block is represented by one session with consecutive occupied periods.
    # Its continuity is enforced by that representation and the hard time bounds.
    for session in timetable.sessions:
        if session.assignment.start_period == 1:
            scores["S4"] += 1

    occupied_by_teacher_day: dict[tuple[str, str], set[int]] = {}
    for session in timetable.sessions:
        key = (session.assignment.teacher_id, session.assignment.day)
        occupied_by_teacher_day.setdefault(key, set()).update(
            _periods(
                session.assignment.start_period,
                session.duration_slots,
            )
        )
    for occupied in occupied_by_teacher_day.values():
        if not occupied:
            continue
        streak = 0
        previous = None
        for period in sorted(occupied):
            streak = streak + 1 if previous is not None and period == previous + 1 else 1
            scores["S5"] += max(0, streak - 2) - max(0, streak - 3)
            previous = period

    return scores


def validate_timetable(problem: SchedulingProblem, timetable: Timetable):
    """Return violations for H1-H9 and scores for S1-S5."""
    subjects = {subject.id: subject for subject in problem.subjects}
    groups = {group.id: group for group in problem.student_groups}
    rooms = {room.id: room for room in problem.rooms}
    teachers = {teacher.id: teacher for teacher in problem.teachers}
    settings = problem.time_structure
    counts = {f"H{index}": 0 for index in range(1, 10)}
    assignment_errors = 0
    seen_session_ids = set()

    for index, session in enumerate(timetable.sessions):
        assignment = session.assignment
        group = groups.get(session.group_id)
        subject = subjects.get(session.subject_id)
        teacher = teachers.get(assignment.teacher_id)
        room = rooms.get(assignment.room_id)

        if session.session_id in seen_session_ids:
            counts["H7"] += 1
        seen_session_ids.add(session.session_id)

        if assignment.session_id != session.session_id:
            assignment_errors += 1
        if group is None or subject is None:
            counts["H7"] += 1
        if assignment.day not in settings.working_days:
            assignment_errors += 1
        if session.duration_slots <= 0:
            assignment_errors += 1
            occupied = set()
        else:
            occupied = _periods(
                assignment.start_period,
                session.duration_slots,
            )

        if (
            assignment.start_period < 1
            or assignment.start_period + session.duration_slots - 1
            > settings.periods_per_day
        ):
            assignment_errors += 1
        if occupied & set(settings.break_periods):
            assignment_errors += 1

        if room is None:
            counts["H5"] += 1
        elif group is not None and room.capacity < group.strength:
            counts["H4"] += 1
        if room is not None and subject is not None:
            required_type = (
                "lab" if subject.subject_type.strip().lower() == "lab"
                else "classroom"
            )
            if room.room_type.strip().lower() != required_type:
                counts["H5"] += 1

        if teacher is None:
            counts["H6"] += 1
        else:
            if session.subject_id not in teacher.subjects_can_teach:
                counts["H6"] += 1
            unavailable = set(teacher.unavailable_slots)
            counts["H6"] += sum(
                1
                for period in occupied
                if f"{assignment.day}_P{period}" in unavailable
            )

        if group is not None and occupied & set(group.lunch_break_periods):
            counts["H9"] += 1

        for other in timetable.sessions[index + 1:]:
            if not _overlap(session, other):
                continue
            if session.group_id == other.group_id:
                counts["H2"] += 1
            if assignment.teacher_id == other.assignment.teacher_id:
                counts["H1"] += 1
            if assignment.room_id == other.assignment.room_id:
                counts["H3"] += 1

    required_session_keys = set()
    for group in problem.student_groups:
        for requirement in group.subject_requirements:
            key = (group.id, requirement.subject_id)
            required_session_keys.add(key)
            matching = [
                session for session in timetable.sessions
                if session.group_id == group.id
                and session.subject_id == requirement.subject_id
            ]
            if len(matching) != requirement.weekly_sessions:
                counts["H7"] += abs(
                    len(matching) - requirement.weekly_sessions
                )
            if any(
                session.duration_slots != requirement.duration_slots
                for session in matching
            ):
                counts["H7"] += sum(
                    session.duration_slots != requirement.duration_slots
                    for session in matching
                )

    for session in timetable.sessions:
        if (session.group_id, session.subject_id) not in required_session_keys:
            counts["H7"] += 1

    for teacher in problem.teachers:
        load = sum(
            session.duration_slots
            for session in timetable.sessions
            if session.assignment.teacher_id == teacher.id
        )
        if load > teacher.maximum_weekly_load:
            counts["H8"] += load - teacher.maximum_weekly_load

    hard_total = sum(counts.values()) + assignment_errors
    explanations = {
        "H1": "Teacher double booking",
        "H2": "Class double booking",
        "H3": "Room double booking",
        "H4": "Room capacity",
        "H5": "Room reference or room/subject type",
        "H6": "Teacher reference, qualification, or availability",
        "H7": "Required subject session count, duration, or reference",
        "H8": "Teacher workload exceeded",
        "H9": "Class lunch break conflict",
    }
    result = {
        constraint_id: {
            "violations": count,
            "explanation": explanations[constraint_id],
        }
        for constraint_id, count in counts.items()
    }
    result["assignment_errors"] = assignment_errors
    result.update(calculate_soft_constraint_penalties(problem, timetable))
    result["_hard_violations"] = hard_total
    result["_soft_penalty"] = sum(
        result[f"S{index}"] for index in range(1, 6)
    )
    result["_total_cost"] = 1000 * hard_total + result["_soft_penalty"]
    return result


def check_hard_constraints(problem, timetable):
    return validate_timetable(problem, timetable)


def validate_schedule(problem, timetable):
    return validate_timetable(problem, timetable)
