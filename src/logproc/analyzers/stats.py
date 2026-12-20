"""Агрегирующие функции над списком записей лога."""
from collections import Counter
from typing import Dict, List, Optional

Record = Dict[str, object]
ERROR_STATUS_FROM = 500


def status_counts(records: List[Record]) -> Dict[int, int]:
    """Количество запросов по HTTP-статусам."""
    return dict(sorted(Counter(r["status"] for r in records).items()))


def level_counts(records: List[Record]) -> Dict[str, int]:
    """Количество записей по уровням."""
    return dict(sorted(Counter(r["level"] for r in records).items()))


def top_path(records: List[Record]) -> Optional[str]:
    """Самый частый путь (None для пустого списка)."""
    if not records:
        return None
    return Counter(r["path"] for r in records).most_common(1)[0][0]


def avg_response_time(records: List[Record]) -> float:
    """Среднее время ответа в мс (0.0 для пустого списка)."""
    if not records:
        return 0.0
    return sum(r["response_ms"] for r in records) / len(records)


def errors_in_period(records: List[Record], start: Optional[str] = None,
                     end: Optional[str] = None) -> int:
    """Число ошибок (ERROR или статус >= 500) за период.

    Границы - строки 'YYYY-MM-DD HH:MM:SS' (см. normalize_bound).
    """
    total = 0
    for rec in records:
        stamp = str(rec["timestamp"])
        if start is not None and stamp < start:
            continue
        if end is not None and stamp > end:
            continue
        if rec["level"] == "ERROR" or rec["status"] >= ERROR_STATUS_FROM:
            total += 1
    return total


def summarize(records: List[Record]) -> Dict[str, object]:
    """Сводка по записям (на базе остальных функций модуля).

    Пять отдельных проходов с Counter оказались быстрее одного
    ручного цикла (см. REPORT.md, раздел 5).
    """
    count = len(records)
    return {
        "total": count,
        "status_counts": status_counts(records),
        "level_counts": level_counts(records),
        "top_path": top_path(records),
        "avg_response_ms": round(avg_response_time(records), 2),
        "errors": errors_in_period(records),
        "first_timestamp": records[0]["timestamp"] if records else None,
        "last_timestamp": records[-1]["timestamp"] if records else None,
    }
