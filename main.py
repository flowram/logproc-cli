"""Точка входа logproc-cli.

Здесь только запуск: вся логика CLI находится в src/logproc/cli.py.
Пример: python main.py -i data/input.log --mode stats
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from logproc.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
