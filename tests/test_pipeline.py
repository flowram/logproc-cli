"""Тесты конвейера LogPipeline."""
import unittest

from tests.helpers import SAMPLE_LOG
from logproc.analyzers import parse_lines
from logproc.factories import create_level_filter, create_status_filter
from logproc.pipeline import LogPipeline


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.records, _ = parse_lines(SAMPLE_LOG.splitlines())
        self.pipeline = LogPipeline([create_level_filter("ERROR"),
                                     create_status_filter(500)])

    def test_process_applies_steps_sequentially(self):
        with self.assertLogs("logproc", level="DEBUG") as captured:
            result = self.pipeline.process(self.records)
        self.assertEqual(len(result), 2)
        self.assertEqual(len(captured.output), 2)

    def test_len_is_number_of_filters(self):
        self.assertEqual(len(self.pipeline), 2)

    def test_iter_yields_filters(self):
        names = [f.__name__ for f in self.pipeline]
        self.assertEqual(names, ["level_filter(ERROR)",
                                 "status_filter(500)"])

    def test_empty_pipeline_returns_copy(self):
        result = LogPipeline([]).process(self.records)
        self.assertEqual(result, self.records)
        self.assertIsNot(result, self.records)

    def test_run_returns_records_and_summary(self):
        result = self.pipeline.run(self.records)
        self.assertEqual(result["summary"]["total"], len(result["records"]))

    def test_process_empty_input(self):
        self.assertEqual(self.pipeline.process([]), [])

    def test_aggregate_summary_fields(self):
        summary = self.pipeline.aggregate(self.records)
        self.assertEqual(summary["errors"], 2)


if __name__ == "__main__":
    unittest.main()
