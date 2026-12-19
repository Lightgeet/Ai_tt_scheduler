# AI Timetable Scheduler — Architecture

## Overview

The project is a Python application with a Streamlit interface. The UI routes
users through dataset loading, scheduling, timetable views, validation,
experiments, manual editing, and export. Solvers operate on shared model
objects; a separate service coordinates solver execution and independently
validates returned schedules.

## Main data flow

1. `src/data/loaders.py` converts CSV rows into the shared scheduling model.
2. `src/data/validation.py` checks input entities, references, and time
   settings before a solver starts.
3. `src/csp/sessions.py` expands weekly requirements into individual sessions;
   `src/csp/domains.py` builds feasible day, period, teacher, and room values.
4. `src/services/scheduler.py` selects a solver and validates its returned
   timetable independently.
5. `src/evaluation/validator.py` checks H1–H9, calculates S1–S5, and computes
   the common cost.
6. Streamlit views display, edit, validate, and export the accepted result.

## Modules

| Module | Responsibility |
|---|---|
| `src/models/` | Scheduling entities, assignments, sessions, and timetables. |
| `src/data/` | CSV parsing and input validation. |
| `src/csp/` | Session expansion, feasible domains, and constraint support. |
| `src/solvers/` | Backtracking, heuristic Backtracking, and Min-Conflicts. |
| `src/evaluation/` | Independent validation, soft scores, and metrics. |
| `src/services/` | Solver orchestration and safe manual-move previews/application. |
| `src/ui/views/` | Streamlit workflows and result presentation. |
| `benchmark.py` | Reproducible benchmark execution and CSV result persistence. |
| `experiments/generate_report.py` | PDF report generation from saved benchmark data. |

## Solver contract and validation boundary

Each solver exposes `solve(problem, time_limit, max_iterations, seed)` and
returns a timetable and metrics, or no timetable with an explicit status. The
orchestration service validates input, invokes the selected solver, and
revalidates every non-empty solver result. A schedule with any hard violation
is rejected, even if a solver reports success.

The hard constraints cover teacher, group, and room collisions; capacity and
room suitability; teacher qualifications and availability; weekly session
requirements; teacher workload; and group lunch periods. The validator also
checks assignment references and valid period ranges. Soft cost uses the
shared formula `1000 × H + S`.

Labs are represented as a single session with a `duration_slots` value. The
session therefore occupies consecutive periods as one block. The current
reported soft scores are S1 gaps, S2 theory spread, S4 first-period avoidance,
and S5 teacher streaks longer than two periods. S3 is structurally satisfied
by the session representation and has no separate numerical score.

## Algorithms

- **Backtracking:** Chronological depth-first assignment with hard-constraint
  pruning.
- **Heuristic Backtracking:** MRV variable selection, Degree tie-breaking, LCV
  value ordering, and forward checking.
- **Min-Conflicts:** Seeded complete initial assignment, selection among
  conflicted variables, cost-based assignment, random walk, and random
  plateau-restart escape.

All solvers return a common timetable type, and final metrics come from
independent evaluation rather than solver estimates.

## User workflows

- Dataset controls load a CSV or either bundled sample dataset.
- Generation selects an algorithm and sets the time, iteration, and seed
  parameters.
- Timetable pages group accepted results by class, teacher, or room.
- The manual editor previews a single session move, validates the complete
  candidate schedule, and changes session state only when hard violations are
  zero.
- Validation presents hard and soft breakdowns; Export produces CSV or Excel.
- Experiments run ten trials per solver and dataset, persist each trial and
  Min-Conflicts cost history, and provide summary tables and plots.

## Reproducibility and failure handling

The standard benchmark uses seeds 42–51, the same time limit for every trial,
and both bundled datasets. Failed and timed-out runs remain in the output.
Results are saved beneath `experiments/results/`. The report generator reads
those files and must not invent or substitute trial outcomes.

Invalid input, empty domains, timeouts, unsuccessful search, and invalid solver
output are distinct statuses. The application does not treat an unsuccessful
or invalid result as a valid schedule.

## Verification commands

```powershell
python -m pytest -q
python benchmark.py
python experiments/generate_report.py
```
