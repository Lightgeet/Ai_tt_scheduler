# AI Timetable Scheduler

A Streamlit application for loading academic scheduling data, generating
conflict-free timetables, independently validating results, comparing solvers,
editing a session safely, and exporting schedules.

## Requirements

- Python 3.10 or later
- Dependencies listed in `requirements.txt`

## Run the application

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

Use the sidebar to navigate between Dashboard, Upload Dataset, Manage Data,
Generate Timetable, Manual Timetable Editor, timetable views, Validation,
Experiments, Export, and About.

The Upload Dataset page accepts the project CSV schema, provides a downloadable
template, and can load the bundled small and large datasets. Both sample files
are validated before scheduling. The scheduler rejects invalid input and
independently validates every solver result.

## Generate, edit, and export

1. Load a CSV or sample dataset.
2. Select a solver on **Generate Timetable**, configure its search limit and
   seed, then generate.
3. Use **Class Timetables**, **Teacher Timetables**, or **Room Timetables** to
   inspect the result.
4. On **Manual Timetable Editor**, propose a new day and starting period for a
   session. The change is applied only if full hard-constraint validation
   passes; rejected moves leave the timetable unchanged.
5. Review the hard/soft validation breakdown and download CSV or Excel from
   **Export**.

## Algorithms and evaluation

The required algorithms are:

- Plain chronological backtracking.
- Heuristic backtracking using MRV, Degree, LCV, and forward checking.
- Seeded Min-Conflicts local search with random-walk and plateau-restart escape.

The independent validator checks hard constraints H1–H9. The reported objective
is `1000 × hard violations + soft penalty`. Soft scores cover class timetable
gaps (S1), subject spread across days (S2), first-period avoidance (S4), and
teacher streaks longer than two periods (S5). Laboratory sessions are
represented as a single multi-period block, so their occupied periods are
contiguous by construction (S3); no separate S3 penalty is currently reported.

Run the required comparison (10 trials for each algorithm on both bundled
datasets, seeds 42–51, 15-second per-run limit):

```powershell
python benchmark.py
```

Results are written under `experiments/results/`: per-trial metrics,
summary statistics, and Min-Conflicts cost history. Use `--trials`,
`--time-limit`, `--base-seed`, and `--output-dir` to run a smaller or
customized check. The Experiments page can run the standard 10-trial suite and
visualize the saved results.

## Tests

```powershell
python -m pytest -q
```

The tests cover data validation, hard/soft constraint scoring, solver
correctness, rejection of invalid solver output, dataset acceptance, and safe
manual session moves.

## Project status and disclosures

The benchmark report is generated from saved trial data with
`python experiments/generate_report.py`; do not present unrun experiments as
results. Team member names and contribution allocations are intentionally left
as placeholders until confirmed by the project team.

**AI assistance disclosure:** Generative AI assistance was used to help inspect,
implement, test, and document portions of this project. The project team should
review all generated changes and disclose tool usage according to its course
rules.
