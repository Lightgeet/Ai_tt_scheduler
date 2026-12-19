# Project Requirements and Implemented Behavior

## Functional requirements

- Load timetable data from the project CSV schema; validate references and
  report actionable input errors.
- Generate schedules using plain Backtracking, heuristic Backtracking, and
  Min-Conflicts.
- Independently validate every returned schedule; never accept an invalid
  result as successful.
- Display schedules by class, teacher, and room.
- Report runtime, search effort, hard violations, soft penalty, and total cost.
- Support safe manual session moves: validate the whole candidate schedule and
  apply it only when no hard constraints are violated.
- Export schedules as CSV and Excel.
- Report failed searches and timeouts with their actual status.
- Run reproducible experiments on the bundled small and large datasets and save
  per-trial metrics, summaries, and Min-Conflicts cost histories.

## Bundled datasets

The small dataset contains 3 student groups, 6 teachers, 4 rooms, and a
five-day, six-period week. The large dataset contains 8 student groups,
15 teachers, 8 rooms, and a five-day, seven-period week. Automated tests load
both files and check their minimum counts, time structures, and input
validation.

The CSV schema is documented by the downloadable template in the application.
Input records include subjects, teachers, student groups, rooms, and time
settings. Session duration is represented explicitly, allowing a lab to occupy
multiple consecutive periods as one scheduled block.

## Hard constraints

The independent validator checks:

- **H1:** A teacher cannot teach overlapping sessions.
- **H2:** A student group cannot attend overlapping sessions.
- **H3:** A room cannot host overlapping sessions.
- **H4:** Room capacity must cover group strength.
- **H5:** The room type must match theory/lab requirements.
- **H6:** Teachers must be qualified and available.
- **H7:** Required weekly session counts and durations must match.
- **H8:** Teacher weekly load must not exceed its limit.
- **H9:** Student groups must not be scheduled during their lunch periods.

The validator also detects invalid references, duplicate or missing sessions,
invalid days, and out-of-range periods. A result is accepted only when the
aggregate hard-violation count is zero.

## Soft evaluation

The implementation reports:

- **S1:** Gaps in a group's daily timetable, excluding configured break and
  lunch periods.
- **S2:** Penalties for required theory sessions that are not spread across
  separate days.
- **S3:** Labs are represented as one multi-period session, which makes the
  periods consecutive by construction. A separate S3 score is not currently
  reported.
- **S4:** Penalty for a session beginning in the first period.
- **S5:** Penalty for teacher streaks longer than two consecutive periods.

The objective is `1000 × hard violations + soft penalty`. The validator, not
the solver's internal bookkeeping, determines the final score and validity.

## Solvers and experiment protocol

1. **Plain Backtracking:** Chronological depth-first assignment.
2. **Heuristic Backtracking:** MRV variable selection, Degree tie-breaking,
   LCV value ordering, and forward checking.
3. **Min-Conflicts:** Seeded complete initial assignment, conflicted-variable
   selection, tie-breaking, random walk, and plateau restart.

The standard comparison runs ten seeds (42–51) per solver and dataset, with a
consistent 15-second time limit. Every attempt, including unsuccessful runs,
is recorded. Runtime, search effort, status, schedule completeness, hard
violations, soft penalty, total cost, and seed are saved. Min-Conflicts
iteration costs are stored for convergence plots.

## Verification

Run the full test suite with `python -m pytest -q`. Run the standard benchmark
with `python benchmark.py`. Results must be generated from actual runs; no
sample or illustrative values are substituted for experimental measurements.
