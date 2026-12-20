"""Тесты настройки логирования."""
import logging
import tempfile
import unittest
from pathlib import Path

from tests.helpers import SAMPLE_LOG  # noqa: F401
from logproc.logger import get_logger, setup_logging


class LoggerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(self._close)
        self.log_file = Path(tmp.name) / "sub" / "app.log"

    @staticmethod
    def _close():
        logger = get_logger()
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()

    def test_creates_two_handlers_and_log_dir(self):
        logger = setup_logging(self.log_file)
        self.assertEqual(len(logger.handlers), 2)
        self.assertTrue(self.log_file.parent.exists())

    def test_verbose_switches_console_level(self):
        quiet = setup_logging(self.log_file, verbose=False)
        console = [h for h in quiet.handlers
                   if type(h) is logging.StreamHandler][0]
        self.assertEqual(console.level, logging.INFO)
        loud = setup_logging(self.log_file, verbose=True)
        console = [h for h in loud.handlers
                   if type(h) is logging.StreamHandler][0]
        self.assertEqual(console.level, logging.DEBUG)

    def test_repeated_setup_does_not_duplicate_handlers(self):
        setup_logging(self.log_file)
        logger = setup_logging(self.log_file)
        self.assertEqual(len(logger.handlers), 2)

    def test_file_gets_debug_and_format_has_level(self):
        logger = setup_logging(self.log_file, verbose=False)
        logger.debug("отладка")
        logger.error("сбой")
        for handler in logger.handlers:
            handler.flush()
        text = self.log_file.read_text(encoding="utf-8")
        self.assertIn("[DEBUG] отладка", text)
        self.assertIn("[ERROR] сбой", text)

    def test_unavailable_log_file_falls_back_to_console(self):
        blocker = self.log_file.parent.parent / "blocker"
        blocker.write_text("x", encoding="utf-8")
        logger = setup_logging(blocker / "app.log")
        self.assertEqual(len(logger.handlers), 1)


if __name__ == "__main__":
    unittest.main()
