"""Run reproducible benchmarks across scheduling algorithms."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from benchmark import main, run_benchmark

__all__ = ["run_benchmark"]


if __name__ == "__main__":
    main()
