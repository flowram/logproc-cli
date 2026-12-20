"""Декораторы: логирование, подсчёт, повтор, замер времени, кэш."""
import functools
import logging
import time
from typing import Any, Callable, Tuple, Type

LOGGER = logging.getLogger("logproc")


def log_calls(func: Callable) -> Callable:
    """Пишет в лог (DEBUG) вызов функции и размер результата."""

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        LOGGER.debug("Вызов %s", func.__qualname__)
        result = func(*args, **kwargs)
        try:
            LOGGER.debug("%s вернула элементов: %d", func.__qualname__,
                         len(result))
        except TypeError:
            LOGGER.debug("%s вернула: %r", func.__qualname__, result)
        return result

    return wrapper


def count_calls(func: Callable) -> Callable:
    """Считает вызовы; счётчик доступен как wrapper.calls."""

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        wrapper.calls += 1
        return func(*args, **kwargs)

    wrapper.calls = 0
    return wrapper


def retry(times: int = 3,
          exceptions: Tuple[Type[BaseException], ...] = (Exception,),
          delay: float = 0.0) -> Callable:
    """Повторяет вызов при указанных исключениях, максимум times раз.

    После последней неудачной попытки исключение пробрасывается.
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            for attempt in range(1, times + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    LOGGER.warning("%s: попытка %d/%d не удалась: %s",
                                   func.__qualname__, attempt, times, exc)
                    if attempt == times:
                        raise
                    if delay:
                        time.sleep(delay)

        return wrapper

    return decorator


def measure_time(func: Callable) -> Callable:
    """НОВЫЙ: замеряет время вызова, пишет в лог и в wrapper.last_duration."""

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        started = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            wrapper.last_duration = time.perf_counter() - started
            LOGGER.debug("%s выполнена за %.6f c", func.__qualname__,
                         wrapper.last_duration)

    wrapper.last_duration = 0.0
    return wrapper


def skip_empty(func: Callable) -> Callable:
    """НОВЫЙ: если список на входе пуст, возвращает [] без вызова функции."""

    @functools.wraps(func)
    def wrapper(records: Any, *args: Any, **kwargs: Any) -> Any:
        if not records:
            return []
        return func(records, *args, **kwargs)

    return wrapper
