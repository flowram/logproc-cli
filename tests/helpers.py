"""Общие тестовые данные и подготовка путей."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _extra in (ROOT / "src", ROOT):
    if str(_extra) not in sys.path:
        sys.path.insert(0, str(_extra))

SAMPLE_LOG = (
    "[2026-12-07 14:32:01] [INFO] /api/users 200 120ms\n"
    "[2026-12-07 14:32:05] [INFO] /api/products 200 95ms\n"
    "[2026-12-07 14:32:10] [ERROR] /api/users 500 234ms\n"
    "[2026-12-07 14:32:15] [WARNING] /api/orders 404 45ms\n"
    "[2026-12-08 09:00:00] [ERROR] /api/orders 500 312ms\n"
)
