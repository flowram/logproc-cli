# REPORT - logproc-cli

## 1. Титульная часть

- **Проект:** logproc-cli
- **Предметная область:** Обработчик логов
- **Автор:** Рудаков Александр Иванович
- **Группа:** ИТ-1


## 2. Описание предметной области

Веб-сервер пишет по строке на каждый запрос:
`[2026-12-07 14:32:10] [ERROR] /api/users 500 234ms`. Вручную искать в
таких файлах ошибки и считать статистику неудобно. Утилита:

- разбирает строки в словари `timestamp, level, path, status, response_ms`
  (regex, нераспознанные строки пропускаются с предупреждением);
- фильтрует записи по уровню, HTTP-статусу, пути (подстрока или маска) и
  периоду времени;
- считает статистику: запросы по статусам и уровням, самый частый путь,
  среднее время ответа, ошибки за период;
- сохраняет результат в JSON и ведет журнал работы `data/app.log`.

Три режима: `process` (конвейер фильтров), `analyze` (через класс-анализатор
с историей операций), `stats` (сводка). Данные: `list[str]` -> `list[dict]`,
формат входа - `.log`.

## 3. Архитектура проекта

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


Коды выхода: 0 - успех, 1 - ошибка входа или аргументов, 2 - ошибка записи, 3 - неверный формат.

Проверка негативных сценариев:

```
$ python main.py -i data/input.log -o data/output.json   -> exit 0
$ python main.py -i missing.log                          -> exit 1
  [ERROR] Не удалось прочитать вход: Файл не найден: missing.log
$ python main.py -i data/                                -> exit 1
  [ERROR] Не удалось прочитать вход: Указана папка, а не файл: data
$ python main.py -i data/empty.log                       -> exit 0
  [WARNING] Файл пуст: data/empty.log
$ python main.py -i data/broken.log                      -> exit 3
  [ERROR] Неверный формат лога: Не распознана ни одна из 1 строк лога
$ python main.py -i data/input.log -o /proc/nope/out.json -> exit 2
  [ERROR] Не удалось сохранить результат /proc/nope/out.json: ...
$ python main.py -i data/input.log --start 2026-13-45    -> exit 1
  [ERROR] Неверный формат даты: ...
```



Фрагмент `data/app.log`:

```
[2026-12-20 10:27:45] [INFO] Запуск logproc-cli v1.0.0
[2026-12-20 10:27:45] [DEBUG] Аргументы: {'input': 'data/input.log', 'output': 'data/output.json', 'mode': 'process', 'verbose': False, 'log_file': 'data/app.log', 'level': None, 'status': None, 'path': None, 'start': None, 'end': None}
[2026-12-20 10:27:45] [INFO] Загружен файл: data/input.log (10 записей)
[2026-12-20 10:27:45] [WARNING] Фильтры не заданы - данные без изменений
[2026-12-20 10:27:45] [INFO] Результат сохранён: data/output.json
[2026-12-20 10:27:45] [INFO] Завершено успешно
[2026-12-20 10:27:45] [INFO] Запуск logproc-cli v1.0.0
[2026-12-20 10:27:45] [DEBUG] Аргументы: {'input': 'missing.log', 'output': 'data/output.json', 'mode': 'process', 'verbose': False, 'log_file': 'data/app.log', 'level': None, 'status': None, 'path': None, 'start': None, 'end': None}
[2026-12-20 10:27:45] [ERROR] Не удалось прочитать вход: Файл не найден: missing.log
```

## 4. Результаты тестирования

86 тестов (один пропускается под root): фабрики, декораторы (включая
`functools.wraps`), анализатор, конвейер, логирование, граничные случаи,
точка входа и коды выхода CLI.

Вывод запуска (`python -m unittest discover tests -v`, итог):

```
test_analyzer_methods_delegate_to_stats (test_analyzers.AnalyzerTest.test_analyzer_methods_delegate_to_stats) ... ok
test_call_applies_filter_and_updates_history (test_analyzers.AnalyzerTest.test_call_applies_filter_and_updates_history) ... ok
test_classmethod_uses_cls_for_subclass (test_analyzers.AnalyzerTest.test_classmethod_uses_cls_for_subclass) ... ok
test_from_file_directory_raises (test_analyzers.AnalyzerTest.test_from_file_directory_raises) ... ok
test_from_file_missing_raises (test_analyzers.AnalyzerTest.test_from_file_missing_raises) ... ok
test_from_file_reads_utf8_file (test_analyzers.AnalyzerTest.test_from_file_reads_utf8_file) ... ok
test_from_records_classmethod (test_analyzers.AnalyzerTest.test_from_records_classmethod) ... ok
test_from_string_empty_is_ok (test_analyzers.AnalyzerTest.test_from_string_empty_is_ok) ... ok
test_from_string_garbage_raises_format_error (test_analyzers.AnalyzerTest.test_from_string_garbage_raises_format_error) ... ok
test_getitem_returns_record (test_analyzers.AnalyzerTest.test_getitem_returns_record) ... ok
test_history_returns_copy (test_analyzers.AnalyzerTest.test_history_returns_copy) ... ok
test_len_and_iter (test_analyzers.AnalyzerTest.test_len_and_iter) ... ok
test_partial_garbage_counts_skipped (test_analyzers.AnalyzerTest.test_partial_garbage_counts_skipped) ... ok
test_records_property_returns_copy (test_analyzers.AnalyzerTest.test_records_property_returns_copy) ... ok
test_str_is_readable (test_analyzers.AnalyzerTest.test_str_is_readable) ... ok
test_parse_line_garbage_returns_none (test_analyzers.ParsingTest.test_parse_line_garbage_returns_none) ... ok
test_parse_line_valid (test_analyzers.ParsingTest.test_parse_line_valid) ... ok
test_parse_lines_counts_skipped_and_ignores_blank (test_analyzers.ParsingTest.test_parse_lines_counts_skipped_and_ignores_blank) ... ok
test_avg_response_empty_is_zero (test_analyzers.StatsTest.test_avg_response_empty_is_zero) ... ok
test_errors_in_period_respects_bounds (test_analyzers.StatsTest.test_errors_in_period_respects_bounds) ... ok
test_status_and_level_counts (test_analyzers.StatsTest.test_status_and_level_counts) ... ok
test_summarize_empty (test_analyzers.StatsTest.test_summarize_empty) ... ok
test_summarize_matches_single_functions (test_analyzers.StatsTest.test_summarize_matches_single_functions) ... ok
test_top_path_empty_is_none (test_analyzers.StatsTest.test_top_path_empty_is_none) ... ok
test_count_calls_counts_each_function_separately (test_decorators.DecoratorsTest.test_count_calls_counts_each_function_separately) ... ok
test_log_calls_handles_non_sized_result (test_decorators.DecoratorsTest.test_log_calls_handles_non_sized_result) ... ok
test_log_calls_returns_result_and_logs (test_decorators.DecoratorsTest.test_log_calls_returns_result_and_logs) ... ok
test_measure_time_records_duration (test_decorators.DecoratorsTest.test_measure_time_records_duration) ... ok
test_retry_does_not_catch_other_exceptions (test_decorators.DecoratorsTest.test_retry_does_not_catch_other_exceptions) ... ok
test_retry_raises_after_all_attempts (test_decorators.DecoratorsTest.test_retry_raises_after_all_attempts) ... ok
test_retry_succeeds_after_failures (test_decorators.DecoratorsTest.test_retry_succeeds_after_failures) ... ok
test_skip_empty_does_not_call_function_for_empty_list (test_decorators.DecoratorsTest.test_skip_empty_does_not_call_function_for_empty_list) ... ok
test_skip_empty_passes_non_empty_list_through (test_decorators.DecoratorsTest.test_skip_empty_passes_non_empty_list_through) ... ok
test_wraps_preserves_metadata (test_decorators.DecoratorsTest.test_wraps_preserves_metadata) ... ok
test_all_modes_work (test_edge_cases.CliExitCodesTest.test_all_modes_work) ... ok
test_broken_format_returns_3 (test_edge_cases.CliExitCodesTest.test_broken_format_returns_3) ... ok
test_directory_as_input_returns_1 (test_edge_cases.CliExitCodesTest.test_directory_as_input_returns_1) ... ok
test_empty_file_warns_and_returns_0 (test_edge_cases.CliExitCodesTest.test_empty_file_warns_and_returns_0) ... ok
test_invalid_date_returns_1 (test_edge_cases.CliExitCodesTest.test_invalid_date_returns_1) ... ok
test_invalid_mode_rejected_by_choices (test_edge_cases.CliExitCodesTest.test_invalid_mode_rejected_by_choices) ... ok
test_log_file_is_appended_not_overwritten (test_edge_cases.CliExitCodesTest.test_log_file_is_appended_not_overwritten) ... ok
test_missing_file_returns_1 (test_edge_cases.CliExitCodesTest.test_missing_file_returns_1) ... ok
test_missing_required_input_exits_with_usage_error (test_edge_cases.CliExitCodesTest.test_missing_required_input_exits_with_usage_error) ... ok
test_no_filters_is_warning_not_error (test_edge_cases.CliExitCodesTest.test_no_filters_is_warning_not_error) ... ok
test_non_utf8_file_returns_3 (test_edge_cases.CliExitCodesTest.test_non_utf8_file_returns_3) ... ok
test_root_main_is_only_an_entry_point (test_edge_cases.CliExitCodesTest.test_root_main_is_only_an_entry_point) ... ok
test_success_creates_output_dir_and_file (test_edge_cases.CliExitCodesTest.test_success_creates_output_dir_and_file) ... ok
test_unreadable_input_returns_1 (test_edge_cases.CliExitCodesTest.test_unreadable_input_returns_1) ... ok
test_unwritable_output_returns_2 (test_edge_cases.CliExitCodesTest.test_unwritable_output_returns_2) ... ok
test_verbose_enables_debug_in_log_and_console (test_edge_cases.CliExitCodesTest.test_verbose_enables_debug_in_log_and_console) ... ok
test_all_records_pass_filter (test_edge_cases.EdgeCasesTest.test_all_records_pass_filter) ... ok
test_analyzer_getitem_out_of_range (test_edge_cases.EdgeCasesTest.test_analyzer_getitem_out_of_range) ... ok
test_division_by_zero_is_avoided_for_average (test_edge_cases.EdgeCasesTest.test_division_by_zero_is_avoided_for_average) ... ok
test_dumps_readable_non_dict_falls_back (test_edge_cases.EdgeCasesTest.test_dumps_readable_non_dict_falls_back) ... ok
test_dumps_readable_roundtrip_is_valid_json (test_edge_cases.EdgeCasesTest.test_dumps_readable_roundtrip_is_valid_json) ... ok
test_empty_input_gives_empty_result (test_edge_cases.EdgeCasesTest.test_empty_input_gives_empty_result) ... ok
test_missing_key_in_record_does_not_raise (test_edge_cases.EdgeCasesTest.test_missing_key_in_record_does_not_raise) ... ok
test_read_text_missing_file_raises (test_edge_cases.EdgeCasesTest.test_read_text_missing_file_raises) ... ok
test_single_record (test_edge_cases.EdgeCasesTest.test_single_record) ... ok
test_write_json_creates_parents (test_edge_cases.EdgeCasesTest.test_write_json_creates_parents) ... ok
test_filter_empty_input_returns_empty (test_factories.FactoriesTest.test_filter_empty_input_returns_empty) ... ok
test_filter_has_readable_name (test_factories.FactoriesTest.test_filter_has_readable_name) ... ok
test_filters_are_independent (test_factories.FactoriesTest.test_filters_are_independent) ... ok
test_filters_do_not_mutate_input (test_factories.FactoriesTest.test_filters_do_not_mutate_input) ... ok
test_level_filter_keeps_only_given_level (test_factories.FactoriesTest.test_level_filter_keeps_only_given_level) ... ok
test_normalize_bound_end_of_day (test_factories.FactoriesTest.test_normalize_bound_end_of_day) ... ok
test_path_filter_mask (test_factories.FactoriesTest.test_path_filter_mask) ... ok
test_path_filter_substring (test_factories.FactoriesTest.test_path_filter_substring) ... ok
test_pipeline_applies_filters_in_order (test_factories.FactoriesTest.test_pipeline_applies_filters_in_order) ... ok
test_pipeline_without_filters_returns_copy (test_factories.FactoriesTest.test_pipeline_without_filters_returns_copy) ... ok
test_status_filter_parametrized (test_factories.FactoriesTest.test_status_filter_parametrized) ... ok
test_time_range_filter_open_ended (test_factories.FactoriesTest.test_time_range_filter_open_ended) ... ok
test_time_range_filter_whole_day_inclusive (test_factories.FactoriesTest.test_time_range_filter_whole_day_inclusive) ... ok
test_time_range_invalid_date_raises (test_factories.FactoriesTest.test_time_range_invalid_date_raises) ... ok
test_creates_two_handlers_and_log_dir (test_logger.LoggerTest.test_creates_two_handlers_and_log_dir) ... ok
test_file_gets_debug_and_format_has_level (test_logger.LoggerTest.test_file_gets_debug_and_format_has_level) ... [2026-12-20 16:40:17] [ERROR] сбой
ok
test_repeated_setup_does_not_duplicate_handlers (test_logger.LoggerTest.test_repeated_setup_does_not_duplicate_handlers) ... ok
test_unavailable_log_file_falls_back_to_console (test_logger.LoggerTest.test_unavailable_log_file_falls_back_to_console) ... [2026-12-20 16:40:17] [WARNING] Файл журнала /tmp/tmpbd2ij_1m/blocker/app.log недоступен: [Errno 17] File exists: '/tmp/tmpbd2ij_1m/blocker'
ok
test_verbose_switches_console_level (test_logger.LoggerTest.test_verbose_switches_console_level) ... ok
test_aggregate_summary_fields (test_pipeline.PipelineTest.test_aggregate_summary_fields) ... ok
test_empty_pipeline_returns_copy (test_pipeline.PipelineTest.test_empty_pipeline_returns_copy) ... ok
test_iter_yields_filters (test_pipeline.PipelineTest.test_iter_yields_filters) ... ok
test_len_is_number_of_filters (test_pipeline.PipelineTest.test_len_is_number_of_filters) ... ok
test_process_applies_steps_sequentially (test_pipeline.PipelineTest.test_process_applies_steps_sequentially) ... ok
test_process_empty_input (test_pipeline.PipelineTest.test_process_empty_input) ... ok
test_run_returns_records_and_summary (test_pipeline.PipelineTest.test_run_returns_records_and_summary) ... ok

----------------------------------------------------------------------
Ran 86 tests in 0.053s

OK
```

 Эти тесты запускаются и через `pytest tests/ -v`.

Покрытие кода (`coverage run -m pytest tests/ -v && coverage report`):

```
================= 86 passed, 12 subtests passed in 0.36s =================
Name                                    Stmts   Miss  Cover
-----------------------------------------------------------
main.py                                     6      0   100%
src/logproc/__init__.py                     5      0   100%
src/logproc/analyzers/__init__.py           4      0   100%
src/logproc/analyzers/analyzer.py          56      0   100%
src/logproc/analyzers/parsing.py           21      0   100%
src/logproc/analyzers/stats.py             30      0   100%
src/logproc/cli.py                        113      3    97%
src/logproc/decorators/__init__.py          2      0   100%
src/logproc/decorators/tools.py            55      1    98%
src/logproc/factories/__init__.py           2      0   100%
src/logproc/factories/transformers.py      64      0   100%
src/logproc/logger.py                      31      0   100%
src/logproc/pipeline/__init__.py            2      0   100%
src/logproc/pipeline/processor.py          24      0   100%
src/logproc/storage.py                     24      0   100%
tests/__init__.py                           0      0   100%
tests/conftest.py                           6      0   100%
tests/helpers.py                            7      1    86%
tests/test_analyzers.py                    97      1    99%
tests/test_decorators.py                   81      2    98%
tests/test_edge_cases.py                  149      1    99%
tests/test_factories.py                    55      1    98%
tests/test_logger.py                       49      1    98%
tests/test_pipeline.py                     33      1    97%
-----------------------------------------------------------
TOTAL                                     916     12    99%
```

Общее покрытие - **99 %**.
Хуже всего покрыты `cli.py` (3 непокрытые строки - редкие ветки обработки
`OSError`) и `decorators/tools.py` (1 строка); непокрытые строки в `tests/`


## 5. Результаты профилирования

Полный отчёт с приложением - в `REPORT_PROFILING.md`; получен скриптом
`python scripts/profile_report.py`.

### 1. cProfile

Каждый режим выполнялся 100 раз на большом наборе (30 000 строк лога).
Три шага фильтрации: маска пути `/api/*`, период `2026-12-07`, уровень
`ERROR`. Режим `stats` считает сводку по всем данным без фильтров.

#### Топ-5 функций по времени (режим process, сортировка по tottime)

Общее время: 3,831 с за 100 прогонов (18073828 вызовов функций).

| № | Функция | Вызовов (ncalls) | tottime, сек | cumtime, сек | Доля tottime |
|---|---|---|---|---|---|
| 1 | `time_filter` (transformers.py:88) | 100 | 0,769 | 1,217 | 20,1 % |
| 2 | `path_filter` (transformers.py:64) | 100 | 0,715 | 1,412 | 18,7 % |
| 3 | `{method 'get' of 'dict' objects}` | 9000350 | 0,692 | 0,692 | 18,1 % |
| 4 | `{method 'match' of 're.Pattern' objects}` | 3000100 | 0,456 | 0,456 | 11,9 % |
| 5 | `level_filter` (transformers.py:36) | 100 | 0,279 | 0,503 | 7,3 % |

Что видно:

- Три фильтра вместе с обслуживающими вызовами (`dict.get`, `re.match`)
  занимают около 76 % времени профиля: 0,769 + 0,715 + 0,279 с собственного
  времени фильтров, 0,692 с на `dict.get` и 0,456 с на `re.match`.
- 9 000 350 вызовов `dict.get` - это ровно по одному на запись в каждом из
  трёх фильтров: 100 × 30 000 × 3.
- 3 000 100 вызовов `re.match` - один на запись в `path_filter`: после
  оптимизации маска компилируется один раз, а не на каждый вызов
  (до оптимизации в топе стояли `fnmatchcase` и `path_filter`, см. раздел 4).
- Режим `analyze` отличается от `process` только обёрткой `LogAnalyzer` и
  текстовым отчётом: 3,702 с против 3,831 с (разница около 3 %).
- Режим `stats` - 2,274 с. В нём лидирует `Counter` (`_count_elements`,
  39 %) и `errors_in_period` (14,5 %), потому что сводка делает пять
  проходов по всем 30 000 записям.

Топ-5 по tottime для режимов `analyze` и `stats` приведены в приложении.

### 2. timeit

Малый набор (`data/input.log`, 10 строк): 1000 вызовов, большой набор
(30 000 строк): 100 вызовов (для `parse_lines` - 20). Фильтры работают с уже
разобранными записями, `parse_lines` измерен отдельно.

#### Малый набор (data/input.log)

| Что измеряли | Число вызовов | Время, сек | мкс/вызов |
|---|---|---|---|
| path_filter | 1000 | 0,001917 | 1,917 |
| time_range_filter | 1000 | 0,000761 | 0,761 |
| level_filter | 1000 | 0,000537 | 0,537 |
| pipeline, 3 шага | 1000 | 0,003134 | 3,134 |
| parse_lines | 1000 | 0,009288 | 9,288 |

#### Большой набор (30000 строк)

| Что измеряли | Число вызовов | Время, сек | мкс/вызов |
|---|---|---|---|
| path_filter | 100 | 0,418972 | 4189,723 |
| time_range_filter | 100 | 0,166366 | 1663,662 |
| level_filter | 100 | 0,106763 | 1067,633 |
| pipeline, 3 шага | 100 | 0,726489 | 7264,891 |
| parse_lines | 20 | 0,655940 | 32796,977 |

Самый дорогой шаг конвейера - `path_filter`: 4 190 мкс против 1 664 и
1 068 мкс у остальных (маска пути проверяется регулярным выражением на
каждую запись). Время конвейера (7 265 мкс) близко к сумме трёх шагов по
отдельности (6 921 мкс). Разбор строк `parse_lines` на большом наборе
(32 797 мкс) в 4,5 раза дороже всего конвейера: при реальном запуске CLI
основное время уходит на чтение и разбор файла.

### 3. Сравнение режимов

| Режим | cProfile, сек (100 прогонов, большой набор) | timeit, мкс/вызов (малый набор) | timeit, мкс/вызов (большой набор) |
|---|---|---|---|
| process | 3,831 | 33,063 | 11087,875 |
| analyze | 3,702 | 34,074 | 10220,083 |
| stats | 2,274 | 7,960 | 9547,422 |

- **process и analyze** на большом наборе близки (11 088 и 10 220 мкс,
  разница в пределах разброса замеров): в обоих режимах работа - три
  одинаковых фильтра. На малом наборе они тоже почти равны (33,1 и 34,1
  мкс); фиксированные затраты на `str(analyzer)` и историю малы.
- **stats** на малом наборе в 4,2 раза быстрее `process` (8,0 против 33,1
  мкс): он не запускает фильтры. На большом наборе выигрыш всего 1,2 раза
  (9 547 против 11 088 мкс): фильтры в `process` быстро сокращают данные
  (после уровня `ERROR` остаётся четверть записей), а `stats` пять раз
  проходит по всем 30 000 записям.
- По cProfile `stats` быстрее `process` в 1,7 раза (2,274 против 3,831 с),
  по timeit - в 1,2 раза: абсолютные значения надёжнее брать из timeit.

### 4. Оптимизации

По результатам профилирования выполнены три оптимизации (замеры на большом
наборе, результат до и после одинаков - проверено в скрипте):

| Что оптимизировали | До, мс | После, мс | Ускорение |
|---|---|---|---|
| path_filter: fnmatchcase на запись -> скомпилированная маска | 7,3 | 4,2 | x1,71 |
| summarize: ручной цикл -> Counter/sum | 11,6 | 9,3 | x1,25 |
| запись JSON: dumps(indent=2) -> dumps_readable | 82,9 | 69,6 | x1,19 |

- **path_filter:** `fnmatchcase` на каждую запись заменён на маску,
  скомпилированную один раз в фабрике (`re.compile(fnmatch.translate(...))`).
  Главный выигрыш: в профиле до этого `fnmatchcase` занимал 14,6 % времени.
- **summarize:** ручной цикл в один проход оказался медленнее, чем несколько
  проходов через `Counter` и `sum` - встроенные функции работают на C.
  Гипотеза «один проход быстрее» не подтвердилась.
- **запись JSON:** `json.dumps(indent=2)` отключает быстрый C-кодировщик;
  `dumps_readable` кодирует каждый элемент списка в одну строку без отступов.
  Выигрыш скромный (около 1,2 раза).

### 5. Выводы и рекомендации по оптимизации

1. **cProfile и timeit дают разные абсолютные значения.** Один прогон
   `process` по cProfile занимает 38,3 мс, по timeit - 11,1 мс: профилировщик
   завышает время примерно в 3,46 раза, потому что отслеживает
   каждый из 18 млн вызовов. Распределение времени между функциями берём из
   cProfile, абсолютные значения - из timeit.
2. **Главная рекомендация: ускорять разбор строк** (`parse_lines`, 32,8 мс на
   30 000 строк - больше, чем весь конвейер). Если формат строки строго
   фиксирован, регулярное выражение можно заменить на `str.split` с
   проверкой полей; для очень больших файлов - разбирать лениво
   (генератором), не держа весь файл в памяти. Сейчас оставлено регулярное
   выражение: оно надёжнее отсеивает мусорные строки.
3. **Убрать лишние `dict.get` в фильтрах.** Записи после `parse_line`
   всегда содержат все ключи, поэтому `r["timestamp"]` вместо
   `r.get("timestamp", "")` сократит 9 млн вызовов (18 % профиля). Пока не
   сделано: защитное чтение нужно для тестов с неполными записями.
4. **Оптимизировать нужно только при больших данных.** На `data/input.log`
   (10 строк) вся обработка занимает 8-34 мкс; запуск `main.py` целиком
   состоит в основном из импортов и разбора аргументов.
5. **Логирование оптимизации не требует:** `logger.debug` в `__call__` и
   конвейере при выключенном DEBUG в топ-5 по времени не попадает.

## 6. Выводы

**Удалось:** модульный пакет с четырьмя подпакетами, три режима CLI, четыре
фильтра-фабрики и `create_pipeline`, пять декораторов (два новых), три
класс-метода, журнал в консоль и файл, коды выхода 0/1/2/3 без трейсбеков,
86 тестов, профилирование с тремя измеренными оптимизациями.

**Не удалось / ограничения:** тест прав на чтение пропускается под root;
код 2 совпадает с кодом argparse для ошибок синтаксиса.

**Что можно улучшить:** ускорить разбор строк (главное узкое место),
потоковое чтение больших логов, поддержка других форматов (nginx/apache),
вывод в CSV, `pyproject.toml` для установки через `pip install -e .`,
GitHub Actions для автозапуска тестов.
