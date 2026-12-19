"""Hybrid scheduling strategy combining complementary solvers."""

import importlib


def solve(problem, time_limit=15, max_iterations=5000, seed=42):
    heuristics = importlib.import_module("src.solvers.heuristics")
    timetable, metrics = heuristics.solve(
        problem,
        time_limit=time_limit,
        max_iterations=max_iterations,
        seed=seed,
    )
    if timetable is not None:
        return timetable, dict(metrics)

    annealing = importlib.import_module("src.solvers.simulated_annealing")
    return annealing.solve(
        problem,
        time_limit=time_limit,
        max_iterations=max_iterations,
        seed=seed,
    )


solve_timetable = solve
