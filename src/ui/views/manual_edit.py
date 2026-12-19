"""Manual timetable editing with immediate hard-constraint validation."""

import streamlit as st

from src.services.timetable_editor import apply_session_move


def _show_validation_errors(validation):
    st.error(
        f"Move rejected: {validation['_hard_violations']} hard violation(s)."
    )
    for constraint_id in [f"H{index}" for index in range(1, 10)]:
        item = validation[constraint_id]
        if item["violations"]:
            st.write(
                f"- {constraint_id}: {item['explanation']} "
                f"({item['violations']})"
            )
    if validation["assignment_errors"]:
        st.write(
            "- Assignment/time-range errors: "
            f"{validation['assignment_errors']}"
        )


def render_manual_edit_page():
    st.markdown(
        """
        <div class="page-header">
            <h1 class="page-title">Manual Timetable Editor</h1>
            <p class="page-subtitle">Move a session and validate the proposed schedule before applying it.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    problem = st.session_state.get("problem")
    timetable = st.session_state.get("generated_timetable")
    if problem is None:
        st.warning("Load a dataset before editing a timetable.")
        return
    if timetable is None or not timetable.sessions:
        st.info("Generate a timetable before editing a session.")
        return

    notice = st.session_state.pop("manual_edit_notice", None)
    if notice:
        st.success(notice)

    session_ids = [session.session_id for session in timetable.sessions]
    with st.form("manual_timetable_move"):
        selected_id = st.selectbox("Session to move", session_ids)
        day = st.selectbox(
            "New day",
            problem.time_structure.working_days,
        )
        start_period = st.selectbox(
            "New starting period",
            range(1, problem.time_structure.periods_per_day + 1),
        )
        submitted = st.form_submit_button("Validate and apply move")

    if not submitted:
        return

    previous_result = st.session_state.get("generation_result") or {}
    updated, validation = apply_session_move(
        problem,
        timetable,
        selected_id,
        day,
        start_period,
    )
    if updated is None:
        _show_validation_errors(validation)
        return

    st.session_state["generated_timetable"] = updated
    st.session_state["generation_result"] = {
        **previous_result,
        "algorithm": "Manual Edit",
        "status": "Success",
        "search_termination": "Manual Edit",
        "runtime_seconds": 0.0,
        "search_effort": 0,
        "edited_session": selected_id,
        "hard_violations": validation["_hard_violations"],
        "soft_penalty": validation["_soft_penalty"],
        "total_cost": validation["_total_cost"],
        "validation": validation,
        "validation_errors": [],
    }
    st.session_state["manual_edit_notice"] = (
        f"Move applied. New soft penalty: {validation['_soft_penalty']}; "
        f"total cost: {validation['_total_cost']}."
    )
    st.rerun()
