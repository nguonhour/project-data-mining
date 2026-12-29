"""Load the PB09 DAG with both Airflow schedules in the isolated runtime."""

import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch


class DagTests(unittest.TestCase):
    def test_task_order_and_schedule(self):
        path = Path("airflow/dags/retailinsight_replay.py")
        for mode, cron in (("daily", "0 0 * * *"), ("demo", "* * * * *")):
            with self.subTest(mode=mode), patch.dict(os.environ, PB09_MODE=mode):
                spec = importlib.util.spec_from_file_location(f"retailinsight_{mode}", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                dag = module.retailinsight_replay
                self.assertEqual(dag.dag_id, "retailinsight_replay")
                self.assertEqual(dag.timetable.expression, cron)
                self.assertEqual(str(dag.timezone), "UTC")
                self.assertFalse(dag.catchup)
                self.assertEqual(dag.max_active_runs, 1)
                self.assertEqual(dag.task_ids, list(module.TASK_IDS))
                for index, name in enumerate(module.TASK_IDS):
                    task = dag.get_task(name)
                    self.assertEqual(task.upstream_task_ids, set(module.TASK_IDS[max(0, index-1):index]))
                    self.assertEqual(task.retries, 2)
                    self.assertEqual(task.retry_delay.total_seconds(), 60)
                    self.assertTrue(task.retry_exponential_backoff)
                self.assertEqual(dag.get_task("report_run").trigger_rule, "all_done")


if __name__ == "__main__":
    unittest.main()
