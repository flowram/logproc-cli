"""Профилирование logproc-cli: cProfile, timeit, сравнение режимов.

Запуск из корня проекта:
    python scripts/profile_report.py            # печатает markdown-блоки
    python scripts/profile_report.py 30000 out.md

Данные: малый набор - data/input.log, большой - сгенерированный лог
(по умолчанию 30 000 строк). Печатает таблицы в формате REPORT_PROFILING.md.
"""
import cProfile
import io
import json
import pstats
import random
import sys
import timeit
from fnmatch import fnmatchcase
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from logproc.analyzers import (  # noqa: E402
    LogAnalyzer, parse_lines, stats)
from logproc.factories import (  # noqa: E402
    create_level_filter, create_path_filter, create_pipeline,
    create_time_range_filter)
from logproc.pipeline import LogPipeline  # noqa: E402
from logproc.storage import dumps_readable  # noqa: E402

PATHS = ["/api/users", "/api/products", "/api/orders", "/api/login"]
LEVELS = [("INFO", 200), ("INFO", 201), ("WARNING", 404), ("ERROR", 500)]
RUNS_BIG = 100
RUNS_SMALL = 1000


def make_log(n_lines: int) -> str:
    """Генерирует текст лога из n_lines строк (фиксированный seed)."""
    rnd = random.Random(42)
    lines = []
    for i in range(n_lines):
        level, status = rnd.choice(LEVELS)
        sec = i % 86400
        stamp = (f"2026-12-07 {sec // 3600:02d}:{sec % 3600 // 60:02d}:"
                 f"{sec % 60:02d}")
        lines.append(f"[{stamp}] [{level}] {rnd.choice(PATHS)} {status} "
                     f"{rnd.randint(20, 500)}ms")
    return "\n".join(lines) + "\n"


def make_filters():
    """Три шага, как в режимах process/analyze."""
    return [create_path_filter("/api/*"),
            create_time_range_filter("2026-12-07"),
            create_level_filter("ERROR")]


def run_process(records):
    """Режим process: конвейер фильтров + сводка."""
    return LogPipeline(make_filters()).run(records)


def run_analyze(records):
    """Режим analyze: анализатор с историей и текстовым отчётом."""
    analyzer = LogAnalyzer.from_records(records)
    for step in make_filters():
        analyzer(step)
    report = {"history": analyzer.history(), "count": len(analyzer),
              "status_counts": analyzer.status_counts(),
              "top_path": analyzer.top_path(),
              "errors": analyzer.errors_in_period()}
    return str(analyzer) + ", ".join(report["history"]), report


def run_stats(records):
    """Режим stats: сводка по всем данным (без фильтров)."""
    return LogAnalyzer.from_records(records).summary()


MODES = {"process": run_process, "analyze": run_analyze,
         "stats": run_stats}


def summarize_manual_loop(records):
    """Прежняя версия summarize: один ручной проход (для сравнения)."""
    statuses, levels, paths = Counter(), Counter(), Counter()
    total_ms = errors = 0
    for rec in records:
        statuses[rec["status"]] += 1
        levels[rec["level"]] += 1
        paths[rec["path"]] += 1
        total_ms += rec["response_ms"]
        if rec["level"] == "ERROR" or rec["status"] >= 500:
            errors += 1
    return statuses, levels, paths, total_ms, errors


def path_filter_fnmatch(pattern):
    """Прежняя версия маски пути: fnmatchcase на каждую запись."""
    def path_filter(records):
        return [r for r in records if fnmatchcase(str(r["path"]), pattern)]
    return path_filter


def fmt(value: float, digits: int = 3) -> str:
    """Число с десятичной запятой."""
    return f"{value:.{digits}f}".replace(".", ",")


def label(key) -> str:
    """Подпись функции для таблицы cProfile."""
    filename, line, name = key
    if filename == "~":
        return "`" + name.replace("<", "{").replace(">", "}") + "`"
    return f"`{name}` ({Path(filename).name}:{line})"


def cprofile_mode(name, func, records, runs):
    """Профилирует runs прогонов режима, возвращает pstats.Stats."""
    profiler = cProfile.Profile()
    profiler.enable()
    for _ in range(runs):
        func(records)
    profiler.disable()
    return pstats.Stats(profiler, stream=io.StringIO())


def top5_table(st) -> str:
    """Markdown-таблица топ-5 по tottime."""
    rows = sorted(st.stats.items(), key=lambda kv: kv[1][2], reverse=True)
    out = ["| № | Функция | Вызовов (ncalls) | tottime, сек | cumtime, сек "
           "| Доля tottime |", "|---|---|---|---|---|---|"]
    for n, (key, (_, ncalls, tt, ct, _)) in enumerate(rows[:5], 1):
        share = tt / st.total_tt * 100
        out.append(f"| {n} | {label(key)} | {ncalls} | {fmt(tt)} | "
                   f"{fmt(ct)} | {fmt(share, 1)} % |")
    return "\n".join(out)


def top5_raw(st) -> str:
    """Классический вывод pstats (топ-5 по tottime)."""
    buf = io.StringIO()
    st.stream = buf
    st.strip_dirs().sort_stats("tottime").print_stats(5)
    return buf.getvalue().strip()


def timeit_line(name, func, number):
    """Возвращает (строка-вывод, секунды, мкс/вызов)."""
    total = timeit.timeit(func, number=number)
    per = total / number * 1e6
    line = (f"{name}: {number} вызовов -> {total:.6f} сек "
            f"({per:.3f} мкс/вызов)")
    return line, total, per


def main() -> None:
    n_big = int(sys.argv[1]) if len(sys.argv) > 1 else 30_000
    out_path = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    small_text = (ROOT / "data" / "input.log").read_text(encoding="utf-8")
    big_text = make_log(n_big)
    small, _ = parse_lines(small_text.splitlines())
    big, _ = parse_lines(big_text.splitlines())
    parts = []

    # 1. cProfile
    cp = {}
    for mode, func in MODES.items():
        cp[mode] = cprofile_mode(mode, func, big, RUNS_BIG)
    st = cp["process"]
    parts.append(f"<!--COUNT {st.total_calls} {fmt(st.total_tt)}-->")
    parts.append("### Топ-5 функций по времени (режим process, сортировка "
                 "по tottime)\n")
    parts.append(f"Общее время: {fmt(st.total_tt)} с за {RUNS_BIG} прогонов "
                 f"({st.total_calls} вызовов функций).\n")
    parts.append(top5_table(st))
    for mode in ("analyze", "stats"):
        parts.append(f"\n<!--TOP {mode}-->")
        parts.append(f"Режим {mode}: общее время {fmt(cp[mode].total_tt)} с, "
                     f"{cp[mode].total_calls} вызовов.\n")
        parts.append(top5_table(cp[mode]))

    # 2. timeit
    small_lines, big_lines = [], []
    rows_small, rows_big = [], []
    funcs = {
        "path_filter": create_path_filter("/api/*"),
        "time_range_filter": create_time_range_filter("2026-12-07"),
        "level_filter": create_level_filter("ERROR"),
        "pipeline, 3 шага": create_pipeline(make_filters()),
    }
    for name, f in funcs.items():
        for data, nruns, lines, rows, tag in (
                (small, RUNS_SMALL, small_lines, rows_small, "SMALL"),
                (big, RUNS_BIG, big_lines, rows_big, "BIG")):
            line, total, per = timeit_line(f"{name}({tag})",
                                           lambda f=f, d=data: f(d), nruns)
            lines.append(line)
            rows.append(f"| {name} | {nruns} | {fmt(total, 6)} | "
                        f"{fmt(per)} |")
    for data, nruns, lines, rows, tag in (
            (small_text.splitlines(), RUNS_SMALL, small_lines, rows_small,
             "SMALL"),
            (big_text.splitlines(), 20, big_lines, rows_big, "BIG")):
        line, total, per = timeit_line(
            f"parse_lines({tag})", lambda d=data: parse_lines(d), nruns)
        lines.append(line)
        rows.append(f"| parse_lines | {nruns} | {fmt(total, 6)} | "
                    f"{fmt(per)} |")
    head = ("| Что измеряли | Число вызовов | Время, сек | мкс/вызов |\n"
            "|---|---|---|---|")
    parts.append("\n<!--TIMEIT-->")
    parts.append("### Малый набор (data/input.log)\n\n" + head + "\n"
                 + "\n".join(rows_small))
    parts.append(f"\n### Большой набор ({n_big} строк)\n\n" + head + "\n"
                 + "\n".join(rows_big))

    # 3. сравнение режимов
    cmp_rows, cmp_lines = [], []
    per_mode = {}
    for mode, func in MODES.items():
        _, _, p_small = timeit_line(f"{mode}", lambda f=func: f(small),
                                    RUNS_SMALL)
        _, _, p_big = timeit_line(f"{mode}", lambda f=func: f(big),
                                  RUNS_BIG)
        per_mode[mode] = (p_small, p_big)
        cmp_rows.append(f"| {mode} | {fmt(cp[mode].total_tt)} | "
                        f"{fmt(p_small)} | {fmt(p_big)} |")
        for tag, data, nruns in (("SMALL", small, RUNS_SMALL),
                                 ("BIG", big, RUNS_BIG)):
            cmp_lines.append(timeit_line(f"режим {mode} ({tag})",
                                         lambda f=func, d=data: f(d),
                                         nruns)[0])
    parts.append("\n<!--MODES-->")
    parts.append("| Режим | cProfile, сек (100 прогонов, большой набор) | "
                 "timeit, мкс/вызов (малый набор) | timeit, мкс/вызов "
                 "(большой набор) |\n|---|---|---|---|\n"
                 + "\n".join(cmp_rows))
    ratio = cp["process"].total_tt / RUNS_BIG * 1e6 / per_mode["process"][1]
    parts.append(f"\n<!--RATIO {ratio:.2f}-->")

    # 4. оптимизации
    old_single = timeit.timeit(lambda: summarize_manual_loop(big),
                               number=20) / 20
    new_multi = timeit.timeit(lambda: stats.summarize(big), number=20) / 20
    payload = {"records": big, "summary": stats.summarize(big)}
    old_json = timeit.timeit(
        lambda: json.dumps(payload, ensure_ascii=False, indent=2),
        number=3) / 3
    new_json = timeit.timeit(lambda: dumps_readable(payload), number=3) / 3
    old_path = path_filter_fnmatch("/api/*")
    new_path = create_path_filter("/api/*")
    assert old_path(big) == new_path(big)
    t_old = timeit.timeit(lambda: old_path(big), number=20) / 20
    t_new = timeit.timeit(lambda: new_path(big), number=20) / 20
    parts.append("\n<!--OPT-->")
    parts.append("| Что оптимизировали | До, мс | После, мс | Ускорение |\n"
                 "|---|---|---|---|")
    parts.append(f"| path_filter: fnmatchcase на запись -> скомпилированная "
                 f"маска | {fmt(t_old * 1000, 1)} | {fmt(t_new * 1000, 1)}"
                 f" | x{fmt(t_old / t_new, 2)} |")
    parts.append(f"| summarize: ручной цикл -> Counter/sum | "
                 f"{fmt(old_single * 1000, 1)} | {fmt(new_multi * 1000, 1)}"
                 f" | x{fmt(old_single / new_multi, 2)} |")
    parts.append(f"| запись JSON: dumps(indent=2) -> dumps_readable | "
                 f"{fmt(old_json * 1000, 1)} | {fmt(new_json * 1000, 1)} | "
                 f"x{fmt(old_json / new_json, 2)} |")

    # приложение
    parts.append("\n<!--APPENDIX-->")
    parts.append("## Приложение. Результаты профилирования\n")
    for mode in MODES:
        parts.append(f"### cProfile, режим {mode} (топ-5 по tottime)\n")
        parts.append("```\n" + top5_raw(cp[mode]) + "\n```\n")
    parts.append("### timeit (полный вывод)\n")
    parts.append("```\n# Отдельные фабрики и конвейер (малый набор)\n"
                 + "\n".join(small_lines)
                 + f"\n\n# Большой набор ({n_big} строк)\n"
                 + "\n".join(big_lines)
                 + "\n\n# Сравнение режимов\n" + "\n".join(cmp_lines)
                 + "\n```")
    text = "\n".join(parts) + "\n"
    if out_path:
        out_path.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
