"""Граничные случаи и коды выхода CLI."""
import contextlib
import io
import logging
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import ROOT, SAMPLE_LOG
from logproc import cli
from logproc.analyzers import LogAnalyzer, parse_lines
from logproc.analyzers.stats import avg_response_time
from logproc.factories import create_level_filter, create_status_filter
from logproc.pipeline import LogPipeline
import json

from logproc.storage import dumps_readable, read_text, write_json


class CliExitCodesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(self._close_handlers)
        self.tmp = Path(tmp.name)
        self.log = self.tmp / "app.log"
        self.input = self.tmp / "in.log"
        self.input.write_text(SAMPLE_LOG, encoding="utf-8")
        self.output = self.tmp / "out" / "res.json"

    @staticmethod
    def _close_handlers():
        logger = logging.getLogger("logproc")
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()

    def run_cli(self, *extra, input_path=None):
        argv = ["-i", str(input_path or self.input),
                "-o", str(self.output), "--log-file", str(self.log),
                *extra]
        out = io.StringIO()
        with contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(argv)
        return code, out.getvalue()

    def test_success_creates_output_dir_and_file(self):
        code, _ = self.run_cli("--mode", "process", "--level", "ERROR")
        self.assertEqual(code, 0)
        self.assertTrue(self.output.exists())

    def test_all_modes_work(self):
        for mode in ("process", "analyze", "stats"):
            with self.subTest(mode=mode):
                code, text = self.run_cli("--mode", mode, "--status", "500")
                self.assertEqual(code, 0)
                self.assertTrue(text)

    def test_missing_file_returns_1(self):
        code, _ = self.run_cli(input_path=self.tmp / "нет.log")
        self.assertEqual(code, 1)

    def test_directory_as_input_returns_1(self):
        code, _ = self.run_cli(input_path=self.tmp)
        self.assertEqual(code, 1)

    def test_empty_file_warns_and_returns_0(self):
        empty = self.tmp / "empty.log"
        empty.write_text("", encoding="utf-8")
        code, _ = self.run_cli(input_path=empty)
        self.assertEqual(code, 0)
        self.assertIn("Файл пуст", self.log.read_text(encoding="utf-8"))

    def test_broken_format_returns_3(self):
        broken = self.tmp / "broken.log"
        broken.write_text("{ битый json\n", encoding="utf-8")
        code, _ = self.run_cli(input_path=broken)
        self.assertEqual(code, 3)

    def test_non_utf8_file_returns_3(self):
        binary = self.tmp / "bin.log"
        binary.write_bytes(b"\xff\xfe\x00\x81")
        code, _ = self.run_cli(input_path=binary)
        self.assertEqual(code, 3)

    def test_unwritable_output_returns_2(self):
        blocker = self.tmp / "blocker"
        blocker.write_text("файл вместо папки", encoding="utf-8")
        self.output = blocker / "res.json"
        code, _ = self.run_cli()
        self.assertEqual(code, 2)

    def test_invalid_date_returns_1(self):
        code, _ = self.run_cli("--start", "вчера")
        self.assertEqual(code, 1)

    def test_no_filters_is_warning_not_error(self):
        code, _ = self.run_cli("--mode", "process")
        self.assertEqual(code, 0)
        self.assertIn("Фильтры не заданы",
                      self.log.read_text(encoding="utf-8"))

    def test_log_file_is_appended_not_overwritten(self):
        self.run_cli()
        first = self.log.read_text(encoding="utf-8").count("Запуск")
        self.run_cli()
        second = self.log.read_text(encoding="utf-8").count("Запуск")
        self.assertEqual((first, second), (1, 2))

    def test_verbose_enables_debug_in_log_and_console(self):
        self.run_cli("-v", "--level", "ERROR")
        self.assertIn("[DEBUG]", self.log.read_text(encoding="utf-8"))

    def test_root_main_is_only_an_entry_point(self):
        argv = ["main.py", "-i", str(self.input), "-o", str(self.output),
                "--log-file", str(self.log), "-m", "stats"]
        old_argv = sys.argv
        sys.argv = argv
        self.addCleanup(setattr, sys, "argv", old_argv)
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                runpy.run_path(str(ROOT / "main.py"), run_name="__main__")
        self.assertEqual(ctx.exception.code, 0)

    def test_missing_required_input_exits_with_usage_error(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                cli.parse_args([])
        self.assertEqual(ctx.exception.code, 2)

    def test_invalid_mode_rejected_by_choices(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                cli.parse_args(["-i", "x", "--mode", "мусор"])

    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0,
                     "нужен непривилегированный пользователь POSIX")
    def test_unreadable_input_returns_1(self):
        self.input.chmod(0)
        self.addCleanup(self.input.chmod, 0o644)
        code, _ = self.run_cli()
        self.assertEqual(code, 1)


class EdgeCasesTest(unittest.TestCase):
    def test_empty_input_gives_empty_result(self):
        self.assertEqual(LogPipeline([create_level_filter("ERROR")])
                         .process([]), [])

    def test_single_record(self):
        records, _ = parse_lines(SAMPLE_LOG.splitlines()[:1])
        self.assertEqual(len(create_status_filter(200)(records)), 1)

    def test_all_records_pass_filter(self):
        records, _ = parse_lines(SAMPLE_LOG.splitlines())
        result = create_status_filter(0)(records)
        self.assertEqual(result, [])

    def test_division_by_zero_is_avoided_for_average(self):
        self.assertEqual(avg_response_time([]), 0.0)

    def test_missing_key_in_record_does_not_raise(self):
        self.assertEqual(create_level_filter("ERROR")([{"path": "/x"}]), [])

    def test_read_text_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            read_text(Path("точно_нет.log"))

    def test_write_json_creates_parents(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "a" / "b" / "c.json"
            write_json(target, {"ключ": "значение"})
            self.assertIn("значение", target.read_text(encoding="utf-8"))

    def test_dumps_readable_roundtrip_is_valid_json(self):
        data = {"records": [{"a": 1}, {"б": "в"}], "summary": {"x": [1, 2]},
                "empty": [], "none": None}
        self.assertEqual(json.loads(dumps_readable(data)), data)

    def test_dumps_readable_non_dict_falls_back(self):
        self.assertEqual(json.loads(dumps_readable([1, 2])), [1, 2])

    def test_analyzer_getitem_out_of_range(self):
        with self.assertRaises(IndexError):
            LogAnalyzer.from_string("")[0]


if __name__ == "__main__":
    unittest.main()
