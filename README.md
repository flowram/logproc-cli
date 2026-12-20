# logproc-cli

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Консольная утилита для разбора и анализа логов веб-сервера: фильтрация
записей по уровню, HTTP-статусу, пути и периоду, статистика запросов,
сохранение результата в JSON.

---
## Предметная область

Лог веб-сервера - текстовый файл, где одна строка = один запрос:

```
[2026-12-07 14:32:10] [ERROR] /api/users 500 234ms
```

Утилита превращает строки в словари
(`timestamp, level, path, status, response_ms`), пропускает их через
конвейер фильтров-замыканий и считает статистику.

Формат входа - `.log`: это построчный текст, а не записи с вложенными
полями, поэтому JSON здесь не нужен.

## Структура проекта

```
logproc-cli/
├── README.md
├── REPORT.md
├── LICENSE
├── requirements.txt
├── .gitignore
├── main.py                  # точка входа
├── data/
│   ├── input.log            # пример входных данных (коммитится)
│   ├── output.json          # результат (в .gitignore)
│   └── app.log              # журнал работы (в .gitignore)
├── src/
│   └──logproc/
│       ├── __init__.py          # реэкспорт + __version__
│       ├── cli.py               # основной main: argparse, режимы, коды выхода
│       ├── logger.py            # setup_logging(): консоль + файл
│       ├── storage.py           # чтение/запись файлов (pathlib, utf-8)
│       ├── factories/           # фабрики-замыкания (фильтры, create_pipeline)
│           ├── __init__.py      
│           └── transformers.py 
│       ├── decorators/          # log_calls, count_calls, retry,
│           ├── __init__.py      
│           └── tools.py
│       ├── analyzers/           # LogAnalyzer + разбор строк + статистика
│           ├── __init__.py 
│           ├── parsing.py
│           ├── stats.py     
│           └── analyzer.py 
│       └── pipeline/            # LogPipeline (process / aggregate / run)
│           ├── __init__.py  
│           └── processor.py 
├── tests/            
│       ├── __init__.py
│       ├── conftest.py          
│       ├── helpers.py 
│       ├── test_analyzers.py
│       ├── test_decorators.py  
│       ├── test_edge_cases.py
│       ├── test_factories.py
│       ├── test_logger.py  
│       └── test_pipeline.py   
├── scripts/
│   └──profile_report.py              # cProfile + timeit
├── examples/
│   └──demo_usage.sh   # примеры запуска
└── REPORT_PROFILING.md      # отчёт о профилировании
```

## Установка

Нужен Python 3.9+. Для запуска утилиты внешние пакеты не требуются.

```bash
git clone https://github.com/flowram/logproc-cli.git
cd logproc-cli
pip install -r requirements.txt   # только pytest и coverage для тестов
```
---
## Примеры запуска

```bash
python main.py --help
python main.py -i data/input.log --mode process --level ERROR
python main.py -i data/input.log --mode analyze --status 500
python main.py -i data/input.log --mode stats --path "/api/users"
python main.py -i data/input.log -m process --path "/api/o*" --start 2026-12-07 -v
```

Еще примеры - в `examples/demo_usage.sh`. Маски путей (`*`, `?`)
заключайте в кавычки, чтобы их не раскрыл shell.

### Режимы

| Режим | Что делает |
|-------|-----------|
| `process` | фильтры -> `LogPipeline` -> JSON с записями и сводкой |
| `analyze` | фильтры через `LogAnalyzer`: история, размер, ошибки за период |
| `stats` | сводка: записи, статусы, уровни, топ-путь, среднее время ответа |

## Формат входного файла

Одна запись на строку: `[дата время] [УРОВЕНЬ] путь статус время_в_мс`.

```
[2026-12-07 14:32:01] [INFO] /api/users 200 120ms
[2026-12-07 14:32:15] [WARNING] /api/orders 404 45ms
[2026-12-07 14:32:25] [ERROR] /api/orders 500 312ms
```

Пустые строки игнорируются, нераспознанные строки пропускаются с
предупреждением. Если не распознана ни одна строка - ошибка формата (код 3).
---

## Аргументы CLI

| Аргумент | Кор. | Тип | Обяз. | По умолчанию | Назначение |
|----------|------|-----|-------|--------------|-----------|
| `--input` | `-i` | str | да | - | входной `.log` файл |
| `--output` | `-o` | str | нет | `data/output.json` | выходной JSON |
| `--mode` | `-m` | choices | нет | `process` | `process` / `analyze` / `stats` |
| `--verbose` | `-v` | флаг | нет | False | DEBUG в консоль |
| `--log-file` | - | str | нет | `data/app.log` | файл журнала |
| `--level` | - | str | нет | None | уровень записи: INFO, WARNING, ERROR |
| `--status` | - | int | нет | None | HTTP-статус, например 500 |
| `--path` | - | str | нет | None | подстрока или маска пути |
| `--start` | - | str | нет | None | начало периода (`YYYY-MM-DD[ HH:MM:SS]`) |
| `--end` | - | str | нет | None | конец периода |
| `--help` | `-h` | - | - | - | справка |

Если ни один фильтр не задан, утилита предупреждает и возвращает данные
без изменений (это не ошибка).

### Коды выхода

| Код | Ситуация |
|-----|----------|
| 0 | успех (в т.ч. пустой входной файл - с предупреждением) |
| 1 | файла нет / это папка / нет прав на чтение / неверная дата |
| 2 | нельзя записать результат; также код ошибки синтаксиса argparse |
| 3 | неверный формат лога (в т.ч. не utf-8) |

---
## Логирование

`src/logproc/logger.py` -> `setup_logging(log_file, verbose)`.
Формат: `[YYYY-MM-DD HH:MM:SS] [LEVEL] сообщение`. Файл `data/app.log`
пишется в режиме дозаписи и содержит все уровни (DEBUG-ERROR); в консоль
идет INFO и выше, а с `-v` - и DEBUG. Результаты работы режимов
печатаются в stdout, журнал - в stderr.

---

## Тестирование

```bash
pytest tests/ -v
# или без pytest:
python -m unittest discover tests -v
```

### Покрытие кода

```bash
coverage run -m pytest tests/ -v
coverage report
```
---

## Профилирование

```bash
python scripts/profile_report.py                  # таблицы в консоль
python scripts/profile_report.py 30000 out.md     # размер набора, файл
python -m cProfile -s cumulative main.py -i data/input.log -m process --level ERROR
```

Результаты и выводы - в `REPORT_PROFILING.md` (кратко - в `REPORT.md`).

---

## Автор

- **Итоговый проект ИКМ, 1 семестр.** Тема 5 - «Обработчик логов».
- **Репозиторий:** https://github.com/flowram/logproc-cli
- **Автор:** Рудаков Александр Иванович, группа ИТ-1
