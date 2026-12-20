"""Основной модуль CLI logproc-cli: аргументы, режимы, коды выхода.

Запускается через корневой main.py (точка входа). Здесь находятся разбор
аргументов, сборка фильтров из фабрик, режимы process / analyze / stats
и перевод исключений в коды выхода. Пользовательский вывод идёт через
sys.stdout, служебные сообщения - через logging.
"""
import argparse
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from . import __version__
from .analyzers import LogAnalyzer, LogFormatError
from .factories import (
    create_level_filter,
    create_path_filter,
    create_pipeline,
    create_status_filter,
    create_time_range_filter,
    normalize_bound,
)
from .logger import setup_logging
from .pipeline import LogPipeline
from .storage import write_json

EXIT_OK = 0
EXIT_INPUT_ERROR = 1
EXIT_WRITE_ERROR = 2
EXIT_FORMAT_ERROR = 3

DEFAULT_OUTPUT = "data/output.json"
DEFAULT_LOG = "data/app.log"

EPILOG = """\
примеры:
  python main.py -i data/input.log --mode process --level ERROR
  python main.py -i data/input.log --mode analyze --status 500
  python main.py -i data/input.log --mode stats --path "/api/users"
  python main.py -i data/input.log -m stats --start 2026-12-07 -v

коды выхода: 0 - успех, 1 - ошибка входного файла/аргументов,
2 - ошибка записи (либо ошибка синтаксиса аргументов argparse),
3 - неверный формат лога.
"""


def _out(text: str) -> None:
    """Выводит результат работы пользователю в stdout."""
    sys.stdout.write(text + "\n")


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """Разбирает аргументы командной строки."""
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Разбор и анализ логов веб-сервера.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-i", "--input", required=True,
                        help="путь к входному .log файлу")
    parser.add_argument("-o", "--output", default=DEFAULT_OUTPUT,
                        help="путь к выходному JSON (по умолч. %(default)s)")
    parser.add_argument("-m", "--mode", choices=["process", "analyze",
                                                 "stats"],
                        default="process",
                        help="режим работы (по умолч. %(default)s)")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="подробный вывод (DEBUG) в консоль")
    parser.add_argument("--log-file", default=DEFAULT_LOG,
                        help="файл журнала (по умолч. %(default)s)")
    parser.add_argument("--level", type=str, default=None,
                        help="оставить записи с уровнем "
                             "(INFO, WARNING, ERROR ...)")
    parser.add_argument("--status", type=int, default=None,
                        help="оставить записи с HTTP-статусом, напр. 500")
    parser.add_argument("--path", type=str, default=None,
                        help="подстрока или маска пути: /api/users, "
                             "'/api/*'")
    parser.add_argument("--start", type=str, default=None,
                        help="начало периода: YYYY-MM-DD или "
                             "'YYYY-MM-DD HH:MM:SS'")
    parser.add_argument("--end", type=str, default=None,
                        help="конец периода (формат как у --start)")
    return parser.parse_args(argv)


def build_filters(args: argparse.Namespace) -> List[Callable]:
    """Собирает список фильтров из заданных пользователем аргументов.

    Raises:
        ValueError: неверный формат --start / --end.
    """
    filters: List[Callable] = []
    if args.level:
        filters.append(create_level_filter(args.level))
    if args.status is not None:
        filters.append(create_status_filter(args.status))
    if args.path:
        filters.append(create_path_filter(args.path))
    if args.start or args.end:
        filters.append(create_time_range_filter(args.start, args.end))
    return filters


def _period(args: argparse.Namespace) -> Dict[str, Optional[str]]:
    """Границы периода в полном формате для errors_in_period."""
    return {
        "start": normalize_bound(args.start) if args.start else None,
        "end": normalize_bound(args.end, end=True) if args.end else None,
    }


def mode_process(analyzer: LogAnalyzer, args: argparse.Namespace,
                 logger: Any) -> Dict[str, Any]:
    """Прогоняет записи через конвейер фильтров."""
    filters = build_filters(args)
    if not filters:
        logger.warning("Фильтры не заданы - данные без изменений")
    result = LogPipeline(filters).run(analyzer.records)
    summary = result["summary"]
    _out(f"Режим process: {len(analyzer)} -> {summary['total']} записей, "
          f"фильтров: {len(filters)}")
    return result


def mode_analyze(analyzer: LogAnalyzer, args: argparse.Namespace,
                 logger: Any) -> Dict[str, Any]:
    """Применяет фильтры через LogAnalyzer, показывает историю."""
    filters = build_filters(args)
    if not filters:
        logger.warning("Фильтры не заданы - данные без изменений")
    before = len(analyzer)
    for step in filters:
        analyzer(step)
    period = _period(args)
    report = {
        "history": analyzer.history(),
        "count_before": before,
        "count_after": len(analyzer),
        "status_counts": analyzer.status_counts(),
        "top_path": analyzer.top_path(),
        "avg_response_ms": round(analyzer.avg_response_time(), 2),
        "errors_in_period": analyzer.errors_in_period(**period),
    }
    _out(str(analyzer))
    _out("История: " + (", ".join(report["history"]) or "-"))
    _out(f"Ошибок за период: {report['errors_in_period']}, "
          f"средний ответ: {report['avg_response_ms']} мс")
    return report


def mode_stats(analyzer: LogAnalyzer, args: argparse.Namespace,
               logger: Any) -> Dict[str, Any]:
    """Выводит сводную статистику (с необязательными фильтрами)."""
    filters = build_filters(args)
    if filters:
        analyzer(create_pipeline(filters))
    summary = analyzer.summary()
    _out(f"Записей: {summary['total']}, ошибок: {summary['errors']}")
    _out(f"Статусы: {summary['status_counts']}")
    _out(f"Уровни: {summary['level_counts']}")
    _out(f"Топ-путь: {summary['top_path']}, "
          f"средний ответ: {summary['avg_response_ms']} мс")
    return summary


MODES: Dict[str, Callable] = {
    "process": mode_process,
    "analyze": mode_analyze,
    "stats": mode_stats,
}


def load_data(path: Path, logger: Any) -> LogAnalyzer:
    """Читает и разбирает лог, предупреждая о пустом файле и мусоре."""
    analyzer = LogAnalyzer.from_file(path)
    if len(analyzer) == 0 and analyzer.skipped == 0:
        logger.warning("Файл пуст: %s", path)
    else:
        logger.info("Загружен файл: %s (%d записей)", path, len(analyzer))
    if analyzer.skipped:
        logger.warning("Пропущено нераспознанных строк: %d",
                       analyzer.skipped)
    return analyzer


def main(argv: Optional[List[str]] = None) -> int:
    """Запускает утилиту и возвращает код выхода."""
    args = parse_args(argv)
    logger = setup_logging(Path(args.log_file), args.verbose)
    logger.info("Запуск logproc-cli v%s", __version__)
    logger.debug("Аргументы: %s", vars(args))

    try:
        build_filters(args)
        _period(args)
    except ValueError as exc:
        logger.error("Неверный формат даты: %s", exc)
        return EXIT_INPUT_ERROR

    try:
        analyzer = load_data(Path(args.input), logger)
    except (FileNotFoundError, IsADirectoryError, PermissionError) as exc:
        logger.error("Не удалось прочитать вход: %s", exc)
        return EXIT_INPUT_ERROR
    except (LogFormatError, UnicodeDecodeError) as exc:
        logger.error("Неверный формат лога: %s", exc)
        return EXIT_FORMAT_ERROR

    result = MODES[args.mode](analyzer, args, logger)

    try:
        write_json(Path(args.output), result)
    except OSError as exc:
        logger.error("Не удалось сохранить результат %s: %s",
                     args.output, exc)
        return EXIT_WRITE_ERROR
    logger.info("Результат сохранён: %s", args.output)
    logger.info("Завершено успешно")
    return EXIT_OK
