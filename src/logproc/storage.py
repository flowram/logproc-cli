"""Чтение входного лога и запись результатов (pathlib, utf-8)."""
import json
from pathlib import Path
from typing import Any


def read_text(path: Path) -> str:
    """Читает текстовый файл целиком.

    Raises:
        FileNotFoundError: файла нет.
        IsADirectoryError: путь указывает на папку.
        PermissionError: нет прав на чтение.
        UnicodeDecodeError: файл не в кодировке utf-8.
    """
    if not path.exists():
        raise FileNotFoundError(f"Файл не найден: {path}")
    if path.is_dir():
        raise IsADirectoryError(f"Указана папка, а не файл: {path}")
    return path.read_text(encoding="utf-8")


def dumps_readable(data: Any) -> str:
    """Сериализует данные в JSON: ключи с отступами, элементы списков в строку.

    json.dumps(indent=...) отключает быстрый C-кодировщик и на 50 тыс.
    записей тратит ~0.26 с; кодирование каждого элемента списка без
    отступов даёт тот же читаемый вид заметно быстрее (см. REPORT.md).
    """
    if not isinstance(data, dict):
        return json.dumps(data, ensure_ascii=False, indent=2)
    parts = []
    for key, value in data.items():
        name = json.dumps(key, ensure_ascii=False)
        if isinstance(value, list) and value:
            items = ",\n".join(
                "    " + json.dumps(item, ensure_ascii=False)
                for item in value)
            parts.append(f"  {name}: [\n{items}\n  ]")
        else:
            body = json.dumps(value, ensure_ascii=False, indent=2)
            parts.append(f"  {name}: " + body.replace("\n", "\n  "))
    return "{\n" + ",\n".join(parts) + "\n}"


def write_json(path: Path, data: Any) -> None:
    """Записывает данные в JSON, создавая недостающие папки.

    Raises:
        PermissionError: нет прав на запись.
        OSError: другие ошибки файловой системы.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps_readable(data), encoding="utf-8")
