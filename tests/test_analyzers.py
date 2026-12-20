"""Тесты LogAnalyzer, парсинга и статистики."""
import tempfile
import unittest
from pathlib import Path

from tests.helpers import SAMPLE_LOG
from logproc.analyzers import (
    LogAnalyzer,
    LogFormatError,
    avg_response_time,
    errors_in_period,
    level_counts,
    parse_line,
    parse_lines,
    status_counts,
    summarize,
    top_path,
)
from logproc.factories import create_level_filter


class ParsingTest(unittest.TestCase):
    def test_parse_line_valid(self):
        rec = parse_line("[2026-12-07 14:32:10] [error] /api/users 500 234ms")
        self.assertEqual(rec["level"], "ERROR")
        self.assertEqual(rec["status"], 500)
        self.assertEqual(rec["response_ms"], 234)

    def test_parse_line_garbage_returns_none(self):
        self.assertIsNone(parse_line("просто мусор"))

    def test_parse_lines_counts_skipped_and_ignores_blank(self):
        records, skipped = parse_lines(
            ["[2026-12-07 14:32:10] [INFO] /a 200 1ms", "", "bad"])
        self.assertEqual((len(records), skipped), (1, 1))


class AnalyzerTest(unittest.TestCase):
    def setUp(self):
        self.analyzer = LogAnalyzer.from_string(SAMPLE_LOG)

    def test_len_and_iter(self):
        self.assertEqual(len(self.analyzer), 5)
        self.assertEqual(len(list(self.analyzer)), 5)

    def test_getitem_returns_record(self):
        self.assertEqual(self.analyzer[0]["path"], "/api/users")

    def test_str_is_readable(self):
        text = str(self.analyzer)
        self.assertIn("5 записей", text)
        self.assertNotIn("object at 0x", text)

    def test_call_applies_filter_and_updates_history(self):
        with self.assertLogs("logproc", level="DEBUG"):
            self.analyzer(create_level_filter("ERROR"))
        self.assertEqual(len(self.analyzer), 2)
        self.assertEqual(self.analyzer.history(), ["level_filter(ERROR)"])

    def test_history_returns_copy(self):
        self.analyzer.history().append("x")
        self.assertEqual(self.analyzer.history(), [])

    def test_records_property_returns_copy(self):
        self.analyzer.records.clear()
        self.assertEqual(len(self.analyzer), 5)

    def test_from_records_classmethod(self):
        analyzer = LogAnalyzer.from_records(self.analyzer.records, "r")
        self.assertEqual((analyzer.name, len(analyzer)), ("r", 5))

    def test_classmethod_uses_cls_for_subclass(self):
        class Child(LogAnalyzer):
            pass

        self.assertIsInstance(Child.from_string(SAMPLE_LOG), Child)

    def test_from_file_reads_utf8_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.log"
            path.write_text(SAMPLE_LOG, encoding="utf-8")
            self.assertEqual(len(LogAnalyzer.from_file(path)), 5)

    def test_from_file_missing_raises(self):
        with self.assertRaises(FileNotFoundError):
            LogAnalyzer.from_file(Path("нет_такого.log"))

    def test_from_file_directory_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(IsADirectoryError):
                LogAnalyzer.from_file(Path(tmp))

    def test_from_string_garbage_raises_format_error(self):
        with self.assertRaises(LogFormatError):
            LogAnalyzer.from_string("{ битый json")

    def test_from_string_empty_is_ok(self):
        analyzer = LogAnalyzer.from_string("")
        self.assertEqual((len(analyzer), analyzer.skipped), (0, 0))

    def test_partial_garbage_counts_skipped(self):
        analyzer = LogAnalyzer.from_string(SAMPLE_LOG + "мусор\n")
        self.assertEqual((len(analyzer), analyzer.skipped), (5, 1))

    def test_analyzer_methods_delegate_to_stats(self):
        self.assertEqual(self.analyzer.status_counts(),
                         {200: 2, 404: 1, 500: 2})
        self.assertEqual(self.analyzer.top_path(), "/api/users")
        self.assertAlmostEqual(self.analyzer.avg_response_time(), 161.2)
        self.assertEqual(self.analyzer.errors_in_period(), 2)
        self.assertEqual(self.analyzer.summary()["total"], 5)


class StatsTest(unittest.TestCase):
    def setUp(self):
        self.records, _ = parse_lines(SAMPLE_LOG.splitlines())

    def test_status_and_level_counts(self):
        self.assertEqual(status_counts(self.records)[500], 2)
        self.assertEqual(level_counts(self.records)["INFO"], 2)

    def test_top_path_empty_is_none(self):
        self.assertIsNone(top_path([]))

    def test_avg_response_empty_is_zero(self):
        self.assertEqual(avg_response_time([]), 0.0)

    def test_errors_in_period_respects_bounds(self):
        self.assertEqual(errors_in_period(
            self.records, "2026-12-08 00:00:00", "2026-12-08 23:59:59"), 1)
        self.assertEqual(errors_in_period(
            self.records, end="2026-12-07 14:32:05"), 0)

    def test_summarize_matches_single_functions(self):
        summary = summarize(self.records)
        self.assertEqual(summary["status_counts"],
                         status_counts(self.records))
        self.assertEqual(summary["top_path"], top_path(self.records))

    def test_summarize_empty(self):
        summary = summarize([])
        self.assertEqual(summary["total"], 0)
        self.assertIsNone(summary["first_timestamp"])


if __name__ == "__main__":
    unittest.main()
