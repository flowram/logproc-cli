"""Конвейер обработки: фильтрация -> агрегация."""
import logging
from typing import Callable, Dict, Iterator, List

from ..analyzers.stats import summarize

Record = Dict[str, object]
Transform = Callable[[List[Record]], List[Record]]
LOGGER = logging.getLogger("logproc")


class LogPipeline:
    """Последовательно применяет фильтры к записям лога."""

    def __init__(self, filters: List[Transform]) -> None:
        self._filters: List[Transform] = list(filters)

    def process(self, records: List[Record]) -> List[Record]:
        """Применяет все фильтры по порядку и возвращает результат."""
        current = list(records)
        for step in self._filters:
            current = step(current)
            LOGGER.debug("Шаг %s: осталось %d записей",
                         getattr(step, "__name__", str(step)), len(current))
        return current

    def aggregate(self, records: List[Record]) -> Dict[str, object]:
        """Сводка по уже отфильтрованным записям."""
        return summarize(records)

    def run(self, records: List[Record]) -> Dict[str, object]:
        """process + aggregate: возвращает записи и сводку."""
        result = self.process(records)
        return {"records": result, "summary": self.aggregate(result)}

    def __len__(self) -> int:
        return len(self._filters)

    def __iter__(self) -> Iterator[Transform]:
        return iter(self._filters)
