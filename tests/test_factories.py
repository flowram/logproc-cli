"""Тесты фабрик-замыканий."""
import unittest

from tests.helpers import SAMPLE_LOG
from logproc.analyzers import parse_lines
from logproc.factories import (
    create_level_filter,
    create_path_filter,
    create_pipeline,
    create_status_filter,
    create_time_range_filter,
    normalize_bound,
)


class FactoriesTest(unittest.TestCase):
    def setUp(self):
        self.records, _ = parse_lines(SAMPLE_LOG.splitlines())

    def test_level_filter_keeps_only_given_level(self):
        result = create_level_filter("error")(self.records)
        self.assertEqual(len(result), 2)
        self.assertTrue(all(r["level"] == "ERROR" for r in result))

    def test_status_filter_parametrized(self):
        for code, expected in [(200, 2), (500, 2), (404, 1), (302, 0)]:
            with self.subTest(code=code):
                result = create_status_filter(code)(self.records)
                self.assertEqual(len(result), expected)

    def test_path_filter_substring(self):
        result = create_path_filter("users")(self.records)
        self.assertEqual(len(result), 2)

    def test_path_filter_mask(self):
        result = create_path_filter("/api/o*")(self.records)
        self.assertEqual({r["path"] for r in result}, {"/api/orders"})

    def test_time_range_filter_whole_day_inclusive(self):
        result = create_time_range_filter("2026-12-07", "2026-12-07")(
            self.records)
        self.assertEqual(len(result), 4)

    def test_time_range_filter_open_ended(self):
        result = create_time_range_filter(start="2026-12-08")(self.records)
        self.assertEqual(len(result), 1)

    def test_time_range_invalid_date_raises(self):
        with self.assertRaises(ValueError):
            create_time_range_filter("не дата")

    def test_normalize_bound_end_of_day(self):
        self.assertEqual(normalize_bound("2026-12-07", end=True),
                         "2026-12-07 23:59:59")

    def test_filters_are_independent(self):
        errors = create_level_filter("ERROR")
        infos = create_level_filter("INFO")
        self.assertEqual(len(errors(self.records)), 2)
        self.assertEqual(len(infos(self.records)), 2)

    def test_filters_do_not_mutate_input(self):
        before = list(self.records)
        create_level_filter("ERROR")(self.records)
        self.assertEqual(self.records, before)

    def test_filter_empty_input_returns_empty(self):
        self.assertEqual(create_level_filter("ERROR")([]), [])

    def test_pipeline_applies_filters_in_order(self):
        pipe = create_pipeline([create_level_filter("ERROR"),
                                create_status_filter(500)])
        self.assertEqual(len(pipe(self.records)), 2)

    def test_pipeline_without_filters_returns_copy(self):
        result = create_pipeline([])(self.records)
        self.assertEqual(result, self.records)
        self.assertIsNot(result, self.records)

    def test_filter_has_readable_name(self):
        self.assertEqual(create_status_filter(500).__name__,
                         "status_filter(500)")


if __name__ == "__main__":
    unittest.main()
