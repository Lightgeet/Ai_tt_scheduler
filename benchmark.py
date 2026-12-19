"""Run reproducible benchmarks on the required datasets and algorithms."""

import argparse
import json
import statistics
from pathlib import Path

import pandas as pd

from src.data.loaders import load_timetable_csv
from src.services.scheduler import schedule_timetable


PROJECT_ROOT = Path(__file__).resolve().parent
DATASETS = {
    "small": PROJECT_ROOT / "data" / "small" / "small_dataset.csv",
    "large": PROJECT_ROOT / "data" / "large" / "large_dataset.csv",
}
SOLVERS = {
    "Plain Backtracking": "src.solvers.backtracking",
    "Heuristic Backtracking (MRV + Degree + FC)": "src.solvers.heuristics",
    "Min-Conflicts": "src.solvers.min_conflicts",
}
RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"


def _write_results(output_dir, trials, histories):
    output_dir.mkdir(parents=True, exist_ok=True)
    trial_frame = pd.DataFrame(trials)
    trial_frame.to_csv(output_dir / "benchmark_trials.csv", index=False)
    history_frame = pd.DataFrame(
        histories,
        columns=[
            "dataset",
            "trial",
            "seed",
            "iteration",
            "hard_violations",
            "soft_penalty",
            "cost",
        ],
    )
    history_frame.to_csv(
        output_dir / "min_conflicts_cost_history.csv",
        index=False,
    )
    return trial_frame


def _summarize(trial_frame):
    summary = []
    for (dataset, algorithm), group in trial_frame.groupby(
        ["dataset", "algorithm"],
        sort=False,
    ):
        runtimes = group["runtime_seconds"].astype(float).tolist()
        successful = group[group["status"] == "Success"]
        valid_soft_scores = successful["soft_penalty"].dropna().astype(float)
        summary.append({
            "dataset": dataset,
            "algorithm": algorithm,
            "trials": len(group),
            "successes": len(successful),
            "success_rate": len(successful) / len(group),
            "mean_runtime_seconds": statistics.mean(runtimes),
            "runtime_stdev_seconds": (
                statistics.stdev(runtimes) if len(runtimes) > 1 else 0.0
            ),
            "mean_soft_penalty": (
                statistics.mean(valid_soft_scores)
                if not valid_soft_scores.empty
                else None
            ),
        })
    return pd.DataFrame(summary)


def run_benchmark(
    trials_per_algorithm=10,
    time_limit=15,
    base_seed=42,
    output_dir=RESULTS_DIR,
):
    """Run all mandatory solver/dataset combinations and save real results."""
    if trials_per_algorithm < 1:
        raise ValueError("trials_per_algorithm must be at least 1")
    if time_limit <= 0:
        raise ValueError("time_limit must be greater than zero")

    output_dir = Path(output_dir)
    trials = []
    histories = []
    for dataset_name, csv_path in DATASETS.items():
        problem = load_timetable_csv(csv_path)
        for algorithm_name, module_name in SOLVERS.items():
            for trial in range(trials_per_algorithm):
                seed = base_seed + trial
                timetable, metrics = schedule_timetable(
                    problem,
                    algorithm=module_name,
                    time_limit=time_limit,
                    max_iterations=5000,
                    seed=seed,
                )
                result = {
                    "dataset": dataset_name,
                    "algorithm": algorithm_name,
                    "solver_module": module_name,
                    "trial": trial + 1,
                    "seed": seed,
                    "time_limit_seconds": time_limit,
                    "status": metrics.get("status", "Unknown"),
                    "search_termination": metrics.get(
                        "search_termination",
                        metrics.get("status", "Unknown"),
                    ),
                    "runtime_seconds": metrics.get("runtime_seconds", 0.0),
                    "scheduled_count": (
                        len(timetable.sessions) if timetable is not None else 0
                    ),
                    "hard_violations": metrics.get("hard_violations"),
                    "soft_penalty": metrics.get("soft_penalty"),
                    "total_cost": metrics.get("total_cost"),
                    "search_effort": metrics.get(
                        "nodes_expanded",
                        metrics.get("iterations", 0),
                    ),
                    "validation_errors": json.dumps(
                        metrics.get("validation_errors", [])
                    ),
                }
                trials.append(result)
                if algorithm_name == "Min-Conflicts":
                    histories.extend(
                        {
                            "dataset": dataset_name,
                            "trial": trial + 1,
                            "seed": seed,
                            **entry,
                        }
                        for entry in metrics.get("history", [])
                    )
                _write_results(output_dir, trials, histories)
                print(
                    f"{dataset_name}: {algorithm_name}, "
                    f"trial {trial + 1}/{trials_per_algorithm}, "
                    f"{result['status']} in {result['runtime_seconds']:.3f}s",
                    flush=True,
                )

    trial_frame = pd.DataFrame(trials)
    summary_frame = _summarize(trial_frame)
    summary_frame.to_csv(output_dir / "benchmark_summary.csv", index=False)
    return trial_frame, summary_frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=10)
    parser.add_argument("--time-limit", type=float, default=15)
    parser.add_argument("--base-seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    _, summary = run_benchmark(
        trials_per_algorithm=args.trials,
        time_limit=args.time_limit,
        base_seed=args.base_seed,
        output_dir=args.output_dir,
    )
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
