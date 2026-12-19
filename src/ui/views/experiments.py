"""Experiments view and reproducible benchmark controls."""

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from benchmark import RESULTS_DIR, run_benchmark


def _show_saved_results():
    trials_path = RESULTS_DIR / "benchmark_trials.csv"
    summary_path = RESULTS_DIR / "benchmark_summary.csv"
    history_path = RESULTS_DIR / "min_conflicts_cost_history.csv"
    if not trials_path.exists() or not summary_path.exists():
        return False

    trials = pd.read_csv(trials_path)
    summary = pd.read_csv(summary_path)
    st.subheader("Benchmark Summary")
    st.dataframe(summary, use_container_width=True)
    st.subheader("Individual Trials")
    st.dataframe(trials, use_container_width=True)

    if not trials.empty:
        runtime_chart = px.bar(
            summary,
            x="algorithm",
            y="mean_runtime_seconds",
            color="dataset",
            barmode="group",
            error_y="runtime_stdev_seconds",
            title="Mean Runtime by Dataset and Algorithm",
        )
        st.plotly_chart(runtime_chart, use_container_width=True)

        quality_chart = px.bar(
            summary,
            x="algorithm",
            y="mean_soft_penalty",
            color="dataset",
            barmode="group",
            title="Mean Soft Penalty (Successful Runs)",
        )
        st.plotly_chart(quality_chart, use_container_width=True)

    if history_path.exists():
        history = pd.read_csv(history_path)
        if not history.empty:
            st.subheader("Min-Conflicts Cost vs. Iteration")
            dataset = st.selectbox(
                "Dataset",
                sorted(history["dataset"].unique()),
                key="min_conflicts_dataset",
            )
            dataset_history = history[history["dataset"] == dataset]
            trial = st.selectbox(
                "Trial",
                sorted(dataset_history["trial"].unique()),
                key="min_conflicts_trial",
            )
            selected = dataset_history[dataset_history["trial"] == trial]
            figure = go.Figure(
                data=go.Scatter(
                    x=selected["iteration"],
                    y=selected["cost"],
                    mode="lines",
                    name=f"{dataset} trial {trial}",
                )
            )
            figure.update_layout(
                xaxis_title="Iteration",
                yaxis_title="Cost (1000 × hard violations + soft penalty)",
                template="plotly_white",
            )
            st.plotly_chart(figure, use_container_width=True)
    return True


def render_experiments_page():
    st.markdown(
        """
        <div class="page-header">
            <h1 class="page-title">Algorithm Experiments & Metrics</h1>
            <p class="page-subtitle">Compare the three required algorithms on both bundled datasets using reproducible trials.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write(
        "Each benchmark run uses 10 trials per algorithm and dataset, "
        "seeds 42–51, a 15-second per-run limit, and independent validation."
    )

    if st.button("Run 10-Trial Benchmark", type="primary"):
        try:
            with st.spinner(
                "Running 60 solver trials. Results are saved after each trial..."
            ):
                run_benchmark()
            st.success(f"Benchmark results saved in {Path(RESULTS_DIR)}.")
            st.rerun()
        except Exception as exc:
            st.error(f"Benchmark failed: {exc}")

    if not _show_saved_results():
        st.info(
            "No completed benchmark results are available yet. "
            "Run the benchmark to generate trial data, summary statistics, "
            "and the Min-Conflicts cost-history graph."
        )
