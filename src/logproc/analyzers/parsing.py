"""Разбор строк лога веб-сервера в словари."""
import re
from typing import Dict, Iterable, List, Optional, Tuple

LINE_RE = re.compile(
    r"^\[(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]\s+"
    r"\[(?P<level>[A-Za-z]+)\]\s+"
    r"(?P<path>\S+)\s+(?P<status>\d{3})\s+(?P<ms>\d+)ms\s*$"
)

Record = Dict[str, object]


class LogFormatError(ValueError):
    """Файл не похож на лог веб-сервера (ни одна строка не разобрана)."""


def parse_line(line: str) -> Optional[Record]:
    """Разбирает одну строку; для мусора возвращает None.

    Пример: '[2026-12-07 14:32:01] [ERROR] /api/users 500 234ms'.
    """
    match = LINE_RE.match(line.strip())
    if match is None:
        return None
    return {
        "timestamp": match["timestamp"],
        "level": match["level"].upper(),
        "path": match["path"],
        "status": int(match["status"]),
        "response_ms": int(match["ms"]),
    }


def parse_lines(lines: Iterable[str]) -> Tuple[List[Record], int]:
    """Разбирает строки. Возвращает (записи, число пропущенных строк).

    Пустые строки не считаются ошибкой и не попадают в пропущенные.
    """
    records: List[Record] = []
    skipped = 0
    for line in lines:
        if not line.strip():
            continue
        parsed = parse_line(line)
        if parsed is None:
            skipped += 1
        else:
            records.append(parsed)
    return records, skipped
