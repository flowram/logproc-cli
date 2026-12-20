"""Настройка логирования пакета (консоль + файл)."""
import logging
from pathlib import Path

LOGGER_NAME = "logproc"
LOG_FORMAT = "[%(asctime)s] [%(levelname)s] %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def get_logger() -> logging.Logger:
    """Возвращает логгер пакета."""
    return logging.getLogger(LOGGER_NAME)


def _reset_handlers(logger: logging.Logger) -> None:
    """Закрывает и убирает старые обработчики (повторный вызов setup)."""
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


def setup_logging(log_file: Path, verbose: bool = False) -> logging.Logger:
    """Настраивает вывод логов в консоль и в файл.

    Args:
        log_file: путь к файлу журнала (дозапись, режим "a").
        verbose: True - в консоль идёт DEBUG, иначе только INFO и выше.

    Returns:
        Настроенный логгер пакета.
    """
    logger = get_logger()
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    _reset_handlers(logger)
    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)

    console = logging.StreamHandler()
    console.setLevel(logging.DEBUG if verbose else logging.INFO)
    console.setFormatter(formatter)
    logger.addHandler(console)

    try:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(
            log_file, mode="a", encoding="utf-8")
    except OSError as exc:
        logger.warning("Файл журнала %s недоступен: %s", log_file, exc)
        return logger
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger
