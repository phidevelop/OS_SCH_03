import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from priosched import Config, compare
from priosched.csv_io import InputError, export_results, load_csv, parse_rows, save_input, settings_to_config

INPUT = os.path.join(ROOT, "input")


class TestCsvInput(unittest.TestCase):
    def test_tc20_valid_sample_loads(self):
        procs, settings = load_csv(os.path.join(INPUT, "02_mixed_arrival.csv"))
        self.assertEqual([p.pid for p in procs], ["P1", "P2", "P3", "P4", "P5"])
        self.assertEqual(settings, {})

    def test_tc21_settings_in_comments(self):
        procs, settings = load_csv(os.path.join(INPUT, "06_starvation_with_aging.csv"))
        cfg = settings_to_config(settings)
        self.assertEqual(cfg.aging_interval, 2)
        self.assertEqual(cfg.starvation_threshold, 30)

    def test_tc22_empty_file(self):
        with self.assertRaises(InputError) as ctx:
            load_csv(os.path.join(INPUT, "invalid_empty.csv"))
        self.assertIn("rỗng", ctx.exception.errors[0])

    def test_tc23_missing_column(self):
        with self.assertRaises(InputError) as ctx:
            load_csv(os.path.join(INPUT, "invalid_missing_column.csv"))
        self.assertIn("priority", ctx.exception.errors[0])

    def test_tc24_invalid_values_report_every_line(self):
        with self.assertRaises(InputError) as ctx:
            load_csv(os.path.join(INPUT, "invalid_values.csv"))
        text = "\n".join(ctx.exception.errors)
        self.assertIn("bị trùng", text)
        self.assertIn("'arrival' = -1", text)
        self.assertIn("'burst' = 0", text)
        self.assertIn("không phải số", text)
        self.assertIn("số nguyên", text)
        self.assertEqual(len(ctx.exception.errors), 5)

    def test_tc25_header_only(self):
        with self.assertRaises(InputError):
            parse_rows("pid,arrival,burst,priority\n")

    def test_tc26_bad_settings(self):
        with self.assertRaises(InputError):
            settings_to_config({"priority_rule": "max", "aging_interval": "-2"})

    def test_tc27_header_case_and_column_order(self):
        procs, _ = parse_rows("Priority,PID,Burst,Arrival\n2,A,5,0\n1,B,3,1\n")
        self.assertEqual((procs[1].pid, procs[1].priority, procs[1].burst, procs[1].arrival), ("B", 1, 3, 1))

    def test_tc28_reserved_pid(self):
        with self.assertRaises(InputError):
            parse_rows("pid,arrival,burst,priority\nIDLE,0,1,1\n")


class TestCsvOutput(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_tc29_save_and_reload_roundtrip(self):
        procs, settings = load_csv(os.path.join(INPUT, "06_starvation_with_aging.csv"))
        cfg = settings_to_config(settings)
        path = os.path.join(self.tmp, "copy.csv")
        save_input(path, procs, cfg)
        procs2, settings2 = load_csv(path)
        self.assertEqual(procs, procs2)
        self.assertEqual(settings_to_config(settings2), cfg)

    def test_tc30_export_writes_all_files(self):
        procs, _ = load_csv(os.path.join(INPUT, "02_mixed_arrival.csv"))
        files = export_results(self.tmp, compare(procs, Config()))
        names = sorted(os.path.basename(f) for f in files)
        self.assertEqual(len(names), 7)
        self.assertIn("summary.csv", names)
        with open(os.path.join(self.tmp, "preemptive_gantt.csv"), encoding="utf-8-sig") as f:
            lines = f.read().strip().splitlines()
        self.assertEqual(lines[0], "pid,start,end,length")
        self.assertEqual(lines[1], "P1,0,1,1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
