from pathlib import Path

import pytest

from src.data.loaders import load_timetable_csv
from src.data.validation import validate_timetable_input
from src.services.scheduler import schedule_timetable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASETS = [
    (
        PROJECT_ROOT / "data" / "small" / "small_dataset.csv",
        3,
        6,
        4,
        6,
    ),
    (
        PROJECT_ROOT / "data" / "large" / "large_dataset.csv",
        8,
        15,
        8,
        7,
    ),
]

SOLVERS = [
    "src.solvers.backtracking",
    "src.solvers.heuristics",
    "src.solvers.min_conflicts",
]
DATASET_PATHS = [dataset[0] for dataset in DATASETS]


@pytest.mark.parametrize(
    ("path", "classes", "teachers", "rooms", "periods"),
    DATASETS,
)
def test_sample_dataset_meets_spec_and_validates(
    path,
    classes,
    teachers,
    rooms,
    periods,
):
    assert path.exists()
    problem = load_timetable_csv(path)

    assert len(problem.student_groups) >= classes
    assert len(problem.teachers) >= teachers
    assert len(problem.rooms) >= rooms
    assert len(problem.time_structure.working_days) == 5
    assert problem.time_structure.periods_per_day == periods
    assert validate_timetable_input(problem) == []


@pytest.mark.parametrize("path", DATASET_PATHS)
@pytest.mark.parametrize("solver", SOLVERS)
def test_mandatory_algorithms_solve_sample_datasets(path, solver):
    problem = load_timetable_csv(path)
    timetable, metrics = schedule_timetable(
        problem,
        algorithm=solver,
        time_limit=15,
        max_iterations=5000,
        seed=42,
    )

    assert timetable is not None, f"{solver} failed: {metrics}"
    assert metrics["status"] == "Success"
    assert metrics["hard_violations"] == 0
    assert metrics["total_cost"] == metrics["soft_penalty"]
    if solver.endswith("min_conflicts"):
        assert metrics["search_termination"] in {
            "Timeout",
            "Iteration Limit Reached",
            "Target Cost Reached",
        }
