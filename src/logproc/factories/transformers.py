"""Фабрики-замыкания: фильтры записей лога и сборка конвейера."""
from datetime import datetime
import re
from fnmatch import translate
from typing import Callable, Dict, List, Optional

from ..decorators import skip_empty

Record = Dict[str, object]
Transform = Callable[[List[Record]], List[Record]]

_WILDCARDS = "*?["
_DATE_ONLY_LEN = 10


def normalize_bound(value: str, end: bool = False) -> str:
    """Приводит границу периода к виду 'YYYY-MM-DD HH:MM:SS'.

    Дата без времени для конца периода означает конец суток.

    Raises:
        ValueError: строка не является датой/датой со временем.
    """
    text = value.strip()
    if len(text) == _DATE_ONLY_LEN:
        parsed = datetime.strptime(text, "%Y-%m-%d")
        suffix = "23:59:59" if end else "00:00:00"
        return f"{parsed:%Y-%m-%d} {suffix}"
    return f"{datetime.strptime(text, '%Y-%m-%d %H:%M:%S'):%Y-%m-%d %H:%M:%S}"


def create_level_filter(level: str) -> Transform:
    """Фильтр: оставляет записи с заданным уровнем (без учёта регистра)."""
    wanted = level.strip().upper()

    @skip_empty
    def level_filter(records: List[Record]) -> List[Record]:
        return [r for r in records if r.get("level") == wanted]

    level_filter.__name__ = f"level_filter({wanted})"
    return level_filter


def create_status_filter(status_code: int) -> Transform:
    """Фильтр: оставляет записи с заданным HTTP-статусом."""

    @skip_empty
    def status_filter(records: List[Record]) -> List[Record]:
        return [r for r in records if r.get("status") == status_code]

    status_filter.__name__ = f"status_filter({status_code})"
    return status_filter


def create_path_filter(path_pattern: str) -> Transform:
    """Фильтр по пути: шаблон с * ? [ - маска, иначе подстрока.

    Маска компилируется один раз: примерно в 1,7 раза быстрее, чем
    fnmatchcase на каждую запись (замеры - REPORT_PROFILING.md).
    """
    use_mask = any(ch in path_pattern for ch in _WILDCARDS)
    mask_match = re.compile(translate(path_pattern)).match

    @skip_empty
    def path_filter(records: List[Record]) -> List[Record]:
        if use_mask:
            return [r for r in records
                    if mask_match(str(r.get("path", "")))]
        return [r for r in records if path_pattern in str(r.get("path", ""))]

    path_filter.__name__ = f"path_filter({path_pattern})"
    return path_filter


def create_time_range_filter(start: Optional[str] = None,
                             end: Optional[str] = None) -> Transform:
    """Фильтр: оставляет записи внутри периода [start, end].

    Границы - 'YYYY-MM-DD' или 'YYYY-MM-DD HH:MM:SS'; любая может
    быть None (период открыт с этой стороны).

    Raises:
        ValueError: граница задана в неверном формате.
    """
    low = normalize_bound(start) if start else None
    high = normalize_bound(end, end=True) if end else None

    @skip_empty
    def time_filter(records: List[Record]) -> List[Record]:
        result = []
        for rec in records:
            stamp = str(rec.get("timestamp", ""))
            if low is not None and stamp < low:
                continue
            if high is not None and stamp > high:
                continue
            result.append(rec)
        return result

    time_filter.__name__ = f"time_filter({low}..{high})"
    return time_filter


def create_pipeline(filters: List[Transform]) -> Transform:
    """Склеивает фильтры в одну функцию (применяются по порядку)."""
    steps = list(filters)

    def pipeline(records: List[Record]) -> List[Record]:
        current = list(records)
        for step in steps:
            current = step(current)
        return current

    pipeline.__name__ = f"pipeline[{len(steps)}]"
    return pipeline
