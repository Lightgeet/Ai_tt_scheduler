"""Run reproducible benchmarks across scheduling algorithms."""

from pathlib import Path

from src.data.loaders import load_timetable_csv
from src.services.scheduler import schedule_timetable


SOLVERS = [
    "src.solvers.backtracking",
    "src.solvers.heuristics",
    "src.solvers.min_conflicts",
    "src.solvers.simulated_annealing",
    "src.solvers.hybrid",
]


def run_benchmark(csv_path, trials=10, time_limit=60):
    problem = load_timetable_csv(csv_path)
    results = []
    for algorithm in SOLVERS:
        for seed in range(trials):
            timetable, metrics = schedule_timetable(
                problem,
                algorithm=algorithm,
                time_limit=time_limit,
                max_iterations=5000,
                seed=seed,
            )
            results.append({
                "algorithm": algorithm,
                "seed": seed,
                "status": metrics.get("status"),
                "runtime_seconds": metrics.get("runtime_seconds", 0),
                "scheduled_count": len(timetable.sessions) if timetable is not None else 0,
                **metrics,
            })
    return results


if __name__ == "__main__":
    fixture = Path("tests/fixtures/test_input.csv")
    for row in run_benchmark(fixture, trials=1):
        print(row)
