"""Класс LogAnalyzer: загрузка лога, трансформации и статистика."""
from pathlib import Path
from typing import Callable, Dict, Iterator, List, Optional

from ..decorators import log_calls
from ..storage import read_text
from . import stats
from .parsing import LogFormatError, parse_lines

Record = Dict[str, object]
Transform = Callable[[List[Record]], List[Record]]


class LogAnalyzer:
    """Хранит записи лога и применяет к ним фильтры.

    Объект создаётся через __init__ или альтернативные конструкторы
    from_file / from_string / from_records.
    """

    def __init__(self, records: List[Record], name: str = "Log",
                 skipped: int = 0) -> None:
        self._records: List[Record] = list(records)
        self._history: List[str] = []
        self.name = name
        self.skipped = skipped

    @classmethod
    def from_string(cls, text: str, name: str = "string") -> "LogAnalyzer":
        """Создаёт анализатор из текста лога.

        Raises:
            LogFormatError: в тексте есть строки, но ни одна не разобрана.
        """
        lines = text.splitlines()
        records, skipped = parse_lines(lines)
        has_content = any(line.strip() for line in lines)
        if has_content and not records:
            raise LogFormatError(
                f"Не распознана ни одна из {skipped} строк лога")
        return cls(records, name=name, skipped=skipped)

    @classmethod
    def from_file(cls, path: Path) -> "LogAnalyzer":
        """Создаёт анализатор из файла лога (utf-8)."""
        return cls.from_string(read_text(Path(path)), name=Path(path).name)

    @classmethod
    def from_records(cls, records: List[Record],
                     name: str = "records") -> "LogAnalyzer":
        """Создаёт анализатор из готового списка записей."""
        return cls(records, name=name)

    @log_calls
    def __call__(self, transform: Transform) -> "LogAnalyzer":
        """Применяет фильтр к данным, запоминает его в истории."""
        self._records = transform(self._records)
        self._history.append(getattr(transform, "__name__", str(transform)))
        return self

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self) -> Iterator[Record]:
        return iter(self._records)

    def __getitem__(self, index: int) -> Record:
        return self._records[index]

    def __str__(self) -> str:
        return (f"LogAnalyzer '{self.name}': {len(self)} записей, "
                f"применено фильтров: {len(self._history)}")

    def history(self) -> List[str]:
        """Имена применённых фильтров (копия)."""
        return list(self._history)

    @property
    def records(self) -> List[Record]:
        """Копия текущего списка записей."""
        return list(self._records)

    def status_counts(self) -> Dict[int, int]:
        """Запросы по статусам."""
        return stats.status_counts(self._records)

    def top_path(self) -> Optional[str]:
        """Самый частый путь."""
        return stats.top_path(self._records)

    def avg_response_time(self) -> float:
        """Среднее время ответа, мс."""
        return stats.avg_response_time(self._records)

    def errors_in_period(self, start: Optional[str] = None,
                         end: Optional[str] = None) -> int:
        """Ошибки за период."""
        return stats.errors_in_period(self._records, start, end)

    def summary(self) -> Dict[str, object]:
        """Полная сводка (один проход)."""
        return stats.summarize(self._records)
