"""Generate a paginated project report from saved benchmark results."""

import argparse
from pathlib import Path
import sys
from xml.sax.saxutils import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from benchmark import DATASETS, RESULTS_DIR
from src.data.loaders import load_timetable_csv


ALGORITHM_NAMES = [
    "Plain Backtracking",
    "Heuristic Backtracking (MRV + Degree + FC)",
    "Min-Conflicts",
]


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        fontSize=24,
        leading=30,
        alignment=TA_CENTER,
        spaceAfter=18,
    ))
    styles.add(ParagraphStyle(
        name="Section",
        parent=styles["Heading1"],
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#183B56"),
        spaceAfter=10,
    ))
    styles.add(ParagraphStyle(
        name="Subsection",
        parent=styles["Heading2"],
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#246B78"),
        spaceBefore=5,
        spaceAfter=5,
    ))
    styles.add(ParagraphStyle(
        name="BodyCompact",
        parent=styles["BodyText"],
        fontSize=9,
        leading=13,
        spaceAfter=7,
    ))
    styles.add(ParagraphStyle(
        name="Small",
        parent=styles["BodyText"],
        fontSize=8,
        leading=10,
    ))
    return styles


def _table(rows, widths=None):
    table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#183B56")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("LEADING", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B7C7D1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            colors.HexColor("#F2F6F8"),
        ]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def _runtime_chart(summary):
    chart = VerticalBarChart()
    chart.x = 50
    chart.y = 35
    chart.width = 435
    chart.height = 175
    chart.data = [
        [
            float(summary.loc[
                (summary["dataset"] == dataset)
                & (summary["algorithm"] == algorithm),
                "mean_runtime_seconds",
            ].iloc[0])
            for algorithm in ALGORITHM_NAMES
        ]
        for dataset in ("small", "large")
    ]
    chart.categoryAxis.categoryNames = ["Backtracking", "Heuristic", "Min-Conflicts"]
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = max(
        1,
        max(max(values) for values in chart.data) * 1.15,
    )
    chart.valueAxis.valueStep = max(1, chart.valueAxis.valueMax / 5)
    chart.valueAxis.labels.fontSize = 8
    chart.groupSpacing = 10
    chart.barSpacing = 2
    chart.bars[0].fillColor = colors.HexColor("#3A86A8")
    chart.bars[1].fillColor = colors.HexColor("#E3A23B")

    drawing = Drawing(500, 245)
    drawing.add(chart)
    return drawing


def _footer(canvas, document):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#D7E0E5"))
    canvas.line(0.65 * inch, 0.55 * inch, 7.85 * inch, 0.55 * inch)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#5C6B73"))
    canvas.drawString(0.7 * inch, 0.35 * inch, "AI Timetable Scheduler")
    canvas.drawRightString(
        7.8 * inch,
        0.35 * inch,
        f"Page {document.page}",
    )
    canvas.restoreState()


def _paragraph(text, styles):
    return Paragraph(text, styles["BodyCompact"])


def generate_report(output_path=None):
    """Build a 7-section PDF using only persisted experiment results."""
    trials_path = RESULTS_DIR / "benchmark_trials.csv"
    summary_path = RESULTS_DIR / "benchmark_summary.csv"
    if not trials_path.exists() or not summary_path.exists():
        raise FileNotFoundError(
            "Benchmark trials and summary are required. Run `python benchmark.py` first."
        )

    trials = pd.read_csv(trials_path)
    summary = pd.read_csv(summary_path)
    required_groups = {
        (dataset, algorithm)
        for dataset in DATASETS
        for algorithm in ALGORITHM_NAMES
    }
    recorded_groups = set(zip(summary["dataset"], summary["algorithm"]))
    if not required_groups.issubset(recorded_groups):
        raise ValueError("Benchmark summary is missing a required dataset/solver combination.")

    output_path = Path(output_path or RESULTS_DIR / "benchmark_report.pdf")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = _styles()
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        rightMargin=0.7 * inch,
        leftMargin=0.7 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.8 * inch,
        title="AI Timetable Scheduler — Project Report",
        author="Project Team",
    )

    story = [
        Spacer(1, 1.2 * inch),
        Paragraph("AI Timetable Scheduler", styles["ReportTitle"]),
        Paragraph(
            "Constraint-based generation, independent validation, and "
            "reproducible algorithm comparison",
            styles["Heading2"],
        ),
        Spacer(1, 0.35 * inch),
        _paragraph(
            "Project report generated from the saved benchmark trial data. "
            "All measured results in this report are read from the recorded "
            "runs; no outcomes are simulated or filled with illustrative values.",
            styles,
        ),
        Spacer(1, 0.45 * inch),
        _table([
            ["Project detail", "Information"],
            ["Course / section", "[To be completed by project team]"],
            ["Institution", "[To be completed by project team]"],
            ["Submission date", "[To be completed by project team]"],
            ["Team members and contributions", "[Names and contributions to be confirmed]"],
        ], [2.2 * inch, 4.7 * inch]),
        Spacer(1, 0.45 * inch),
        _paragraph(
            "<b>AI assistance disclosure:</b> Generative AI assistance was used "
            "to help inspect, implement, test, and document portions of this "
            "project. The project team must review the changes and follow "
            "course disclosure requirements.",
            styles,
        ),
        PageBreak(),
    ]

    story.extend([
        Paragraph("1. Scope and datasets", styles["Section"]),
        _paragraph(
            "The application schedules required class sessions into days, "
            "periods, teachers, and rooms. It supports CSV loading, sample "
            "datasets, solver execution, schedule views, hard/soft validation, "
            "safe manual moves, and CSV/Excel export.",
            styles,
        ),
        Paragraph("Verified dataset sizes", styles["Subsection"]),
    ])
    dataset_rows = [["Dataset", "Groups", "Teachers", "Rooms", "Days", "Periods/day", "Required sessions"]]
    for name, csv_path in DATASETS.items():
        problem = load_timetable_csv(csv_path)
        required_sessions = sum(
            requirement.weekly_sessions
            for group in problem.student_groups
            for requirement in group.subject_requirements
        )
        dataset_rows.append([
            name.title(),
            str(len(problem.student_groups)),
            str(len(problem.teachers)),
            str(len(problem.rooms)),
            str(len(problem.time_structure.working_days)),
            str(problem.time_structure.periods_per_day),
            str(required_sessions),
        ])
    story.extend([
        _table(dataset_rows),
        Spacer(1, 0.15 * inch),
        _paragraph(
            "The bundled small and large inputs are checked by automated tests "
            "for entity counts, five working days, period structure, and input "
            "validation. Every sample benchmark uses these same CSV files.",
            styles,
        ),
        Paragraph("Input processing", styles["Subsection"]),
        _paragraph(
            "CSV records are converted into shared subject, teacher, group, "
            "room, and time-structure entities. Weekly requirements expand "
            "into individual sessions. A candidate domain contains feasible "
            "placements, while input validation catches inconsistent "
            "references before search starts.",
            styles,
        ),
        PageBreak(),
    ])

    story.extend([
        Paragraph("2. System architecture", styles["Section"]),
        _paragraph(
            "The Streamlit interface calls data-loading and validation "
            "functions, then delegates scheduling to a common service. The "
            "service imports the selected solver, captures its metrics, and "
            "runs a separate timetable validator before accepting its output.",
            styles,
        ),
        _table([
            ["Layer", "Role"],
            ["Data", "Parse CSV inputs and validate entities/references."],
            ["CSP", "Expand sessions and build feasible assignment domains."],
            ["Solvers", "Search for assignments using a shared model."],
            ["Evaluation", "Independently verify H1–H9 and calculate soft scores."],
            ["Services/UI", "Coordinate scheduling, safe edits, views, and export."],
            ["Experiments", "Persist trials, summaries, and local cost histories."],
        ], [1.35 * inch, 5.55 * inch]),
        Spacer(1, 0.18 * inch),
        Paragraph("Result acceptance boundary", styles["Subsection"]),
        _paragraph(
            "A solver's self-reported success is not sufficient. The service "
            "rechecks all hard constraints and rejects a timetable with any "
            "hard violation. The manual editor follows the same rule: it "
            "applies a move only after validating the complete candidate.",
            styles,
        ),
        Paragraph("Failure statuses", styles["Subsection"]),
        _paragraph(
            "Invalid input, empty domains, timeouts, unsuccessful search, and "
            "invalid solver output are reported distinctly. Failed trials "
            "remain in the benchmark data rather than being filtered out.",
            styles,
        ),
        PageBreak(),
    ])

    story.extend([
        Paragraph("3. Algorithms and evaluation", styles["Section"]),
        _table([
            ["Algorithm", "Implementation approach"],
            ["Plain Backtracking", "Chronological depth-first assignment with hard-constraint pruning."],
            ["Heuristic Backtracking", "MRV variable ordering, Degree tie-breaking, LCV value ordering, and forward checking."],
            ["Min-Conflicts", "Seeded complete assignment, conflicted-variable selection, cost-based repair, random walk, and plateau restart."],
        ], [1.65 * inch, 5.25 * inch]),
        Spacer(1, 0.2 * inch),
        Paragraph("Hard constraints", styles["Subsection"]),
        _table([
            ["ID", "Validation rule"],
            ["H1–H3", "No overlapping teacher, class, or room assignments."],
            ["H4–H6", "Sufficient room capacity, suitable room type, qualified/available teacher."],
            ["H7–H9", "Required weekly sessions/duration, teacher load limit, no class during lunch."],
        ], [1.0 * inch, 5.9 * inch]),
        Spacer(1, 0.2 * inch),
        Paragraph("Soft objective", styles["Subsection"]),
        _paragraph(
            "The reported cost is <b>1000 × hard violations + soft penalty</b>. "
            "S1 measures group timetable gaps, S2 rewards theory sessions "
            "spread across days, S4 penalizes first-period starts, and S5 "
            "penalizes teacher streaks longer than two periods. Labs are a "
            "single multi-period session, so occupied periods are consecutive "
            "by construction; S3 has no separate numeric penalty.",
            styles,
        ),
        PageBreak(),
    ])

    story.extend([
        Paragraph("4. Experimental method", styles["Section"]),
        _paragraph(
            "The benchmark executes the three required algorithms on both "
            "bundled datasets. Ten trials per algorithm/dataset use seeds "
            "42–51. Each run has the same 15-second time limit and 5,000 "
            "iteration/search-node setting. Backtracking is deterministic "
            "under the current implementation; randomized methods receive "
            "the recorded seed.",
            styles,
        ),
        _table([
            ["Recorded field", "Purpose"],
            ["Status and scheduled count", "Distinguish successful, partial, timed-out, and failed runs."],
            ["Runtime and search effort", "Compare time and solver-specific work."],
            ["Hard violations / soft penalty / total cost", "Compare independently validated quality."],
            ["Seed and time limit", "Reproduce and interpret each trial."],
            ["Min-Conflicts iteration history", "Plot cost against iteration for a selected run."],
        ], [2.2 * inch, 4.7 * inch]),
        Spacer(1, 0.2 * inch),
        _paragraph(
            "Per-trial rows are saved in "
            "<b>experiments/results/benchmark_trials.csv</b>, aggregate "
            "statistics in <b>benchmark_summary.csv</b>, and Min-Conflicts "
            "iteration data in <b>min_conflicts_cost_history.csv</b>. The "
            "application and report generator read those persisted files.",
            styles,
        ),
        Paragraph("Reproduction", styles["Subsection"]),
        _paragraph(
            "Run <b>python benchmark.py</b> from the project root to execute "
            "the standard suite. The command-line options allow a different "
            "trial count, time limit, seed base, or output directory. The "
            "report can be regenerated with "
            "<b>python experiments/generate_report.py</b>.",
            styles,
        ),
        PageBreak(),
    ])

    summary_rows = [[
        "Dataset",
        "Algorithm",
        "Success",
        "Mean time (s)",
        "SD time (s)",
        "Mean soft",
    ]]
    for _, row in summary.iterrows():
        summary_rows.append([
            str(row["dataset"]).title(),
            escape(str(row["algorithm"])),
            f"{int(row['successes'])}/{int(row['trials'])}",
            f"{float(row['mean_runtime_seconds']):.3f}",
            f"{float(row['runtime_stdev_seconds']):.3f}",
            (
                f"{float(row['mean_soft_penalty']):.2f}"
                if pd.notna(row["mean_soft_penalty"])
                else "N/A"
            ),
        ])
    story.extend([
        Paragraph("5. Measured results", styles["Section"]),
        _paragraph(
            f"This section summarizes {len(trials)} persisted trial records. "
            "Success counts include only schedules accepted by the independent "
            "validator. Mean soft penalty is calculated over successful runs; "
            "N/A indicates that a solver had no successful trial for that row.",
            styles,
        ),
        _table(
            summary_rows,
            [0.65 * inch, 2.4 * inch, 0.65 * inch, 0.85 * inch, 0.75 * inch, 0.65 * inch],
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("Mean runtime by dataset", styles["Subsection"]),
        _paragraph(
            "Blue bars: small dataset. Amber bars: large dataset.",
            styles,
        ),
        _runtime_chart(summary),
        PageBreak(),
    ])

    successful = trials[trials["status"] == "Success"]
    fastest = (
        summary.sort_values("mean_runtime_seconds")
        .iloc[0]
        if not summary.empty
        else None
    )
    best_soft = summary.dropna(subset=["mean_soft_penalty"])
    best_soft = best_soft.sort_values("mean_soft_penalty").iloc[0] if not best_soft.empty else None
    story.extend([
        Paragraph("6. Interpretation and limitations", styles["Section"]),
        _paragraph(
            f"The completed dataset contains {len(trials)} trials, of which "
            f"{len(successful)} returned schedules accepted by the validator "
            f"({(len(successful) / len(trials) * 100):.1f}% overall success).",
            styles,
        ),
    ])
    valid_at_timeout = trials[
        (trials["status"] == "Success")
        & (trials["search_termination"] == "Timeout")
    ]
    if not valid_at_timeout.empty:
        story.append(_paragraph(
            f"{len(valid_at_timeout)} successful trial(s) returned a valid "
            "schedule at the time limit. Their result is feasible, but the "
            "search was cut off before further soft-score optimization.",
            styles,
        ))
    if fastest is not None:
        story.append(_paragraph(
            f"Across the six dataset/algorithm summary groups, the lowest "
            f"mean runtime is {float(fastest['mean_runtime_seconds']):.3f} "
            f"seconds for {escape(str(fastest['algorithm']))} on the "
            f"{escape(str(fastest['dataset']))} dataset.",
            styles,
        ))
    if best_soft is not None:
        story.append(_paragraph(
            f"The lowest mean soft penalty among groups with successful runs "
            f"is {float(best_soft['mean_soft_penalty']):.2f} for "
            f"{escape(str(best_soft['algorithm']))} on the "
            f"{escape(str(best_soft['dataset']))} dataset.",
            styles,
        ))
    story.extend([
        Paragraph("Scope and limitations", styles["Subsection"]),
        _paragraph(
            "The experimental conclusions apply only to the bundled input "
            "instances and recorded configuration. The 15-second limit can "
            "censor slow searches. Search-effort counters differ by solver "
            "implementation and should be interpreted alongside runtime and "
            "status, not as identical units of work.",
            styles,
        ),
        _paragraph(
            "Soft preferences are simplified numeric proxies. In particular, "
            "first-period avoidance is used as the current teacher preference "
            "proxy. Lab continuity follows from representing each lab as one "
            "duration-bearing session rather than a separately optimized "
            "soft score.",
            styles,
        ),
        PageBreak(),
    ])

    story.extend([
        Paragraph("7. Verification, contributions, and disclosure", styles["Section"]),
        _paragraph(
            "Automated tests cover input validation, hard-constraint detection, "
            "soft scoring, invalid solver-output rejection, mandatory solver "
            "execution on both datasets, and accept/reject behavior for manual "
            "moves. The full suite should be run with "
            "<b>python -m pytest -q</b> before submission.",
            styles,
        ),
        Paragraph("Team contribution record", styles["Subsection"]),
        _table([
            ["Team member", "Verified contribution"],
            ["[Member 1 — name/ID]", "[To be completed and confirmed by team]"],
            ["[Member 2 — name/ID]", "[To be completed and confirmed by team]"],
            ["[Member 3 — name/ID]", "[To be completed and confirmed by team]"],
            ["[Additional members]", "[Add rows only after team confirmation]"],
        ], [2.1 * inch, 4.8 * inch]),
        Spacer(1, 0.18 * inch),
        Paragraph("AI assistance disclosure", styles["Subsection"]),
        _paragraph(
            "Generative AI assistance was used to help inspect, implement, test, "
            "and document portions of this project. The project team must "
            "review the code and report, confirm all results against the saved "
            "trial data, and update this disclosure to comply with institutional "
            "requirements.",
            styles,
        ),
        Paragraph("Submission checklist", styles["Subsection"]),
        _paragraph(
            "Confirm team names and contributions; include the test and "
            "benchmark outputs; review the PDF against the course rubric; and "
            "retain the CSV trial, summary, and cost-history files alongside "
            "this report.",
            styles,
        ),
    ])

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return output_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report_path = generate_report(args.output)
    print(f"Generated report: {report_path}")


if __name__ == "__main__":
    main()
