"""Тесты декораторов."""
import unittest

from tests.helpers import SAMPLE_LOG  # noqa: F401
from logproc.decorators import (
    count_calls,
    log_calls,
    measure_time,
    retry,
    skip_empty,
)


class DecoratorsTest(unittest.TestCase):
    def test_log_calls_returns_result_and_logs(self):
        @log_calls
        def double(items):
            return items * 2

        with self.assertLogs("logproc", level="DEBUG") as captured:
            result = double([1])
        self.assertEqual(result, [1, 1])
        self.assertTrue(any("double" in m for m in captured.output))

    def test_log_calls_handles_non_sized_result(self):
        @log_calls
        def number():
            return 5

        with self.assertLogs("logproc", level="DEBUG"):
            self.assertEqual(number(), 5)

    def test_count_calls_counts_each_function_separately(self):
        @count_calls
        def first():
            return 1

        @count_calls
        def second():
            return 2

        first()
        first()
        second()
        self.assertEqual((first.calls, second.calls), (2, 1))

    def test_retry_succeeds_after_failures(self):
        state = {"n": 0}

        @retry(times=3, exceptions=(ValueError,))
        def flaky():
            state["n"] += 1
            if state["n"] < 3:
                raise ValueError("fail")
            return "ok"

        with self.assertLogs("logproc", level="WARNING"):
            self.assertEqual(flaky(), "ok")
        self.assertEqual(state["n"], 3)

    def test_retry_raises_after_all_attempts(self):
        @retry(times=2, exceptions=(ValueError,))
        def always_fails():
            raise ValueError("boom")

        with self.assertLogs("logproc", level="WARNING"):
            with self.assertRaises(ValueError):
                always_fails()

    def test_retry_does_not_catch_other_exceptions(self):
        @retry(times=3, exceptions=(ValueError,))
        def wrong_type():
            raise KeyError("k")

        with self.assertRaises(KeyError):
            wrong_type()

    def test_wraps_preserves_metadata(self):
        for deco in (log_calls, count_calls, measure_time, skip_empty,
                     retry(times=2)):
            with self.subTest(deco=deco):
                @deco
                def documented():
                    """Документация."""

                self.assertEqual(documented.__name__, "documented")
                self.assertEqual(documented.__doc__, "Документация.")

    def test_measure_time_records_duration(self):
        @measure_time
        def work():
            return sum(range(1000))

        with self.assertLogs("logproc", level="DEBUG"):
            self.assertEqual(work(), 499500)
        self.assertGreaterEqual(work.last_duration, 0.0)

    def test_skip_empty_does_not_call_function_for_empty_list(self):
        @count_calls
        def inner(records):
            return records

        wrapped = skip_empty(inner)
        self.assertEqual(wrapped([]), [])
        self.assertEqual(inner.calls, 0)

    def test_skip_empty_passes_non_empty_list_through(self):
        @skip_empty
        def first_two(records):
            return records[:2]

        self.assertEqual(first_two([1, 2, 3]), [1, 2])


if __name__ == "__main__":
    unittest.main()
