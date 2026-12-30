import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from oracle import tick_oracle
from priosched import Config, Process, compare, schedule
from priosched.models import HIGHER_IS_HIGHER, IDLE, LOWER_IS_HIGHER, TIE_ARRIVAL, TIE_PID


def P(pid, at, bt, pr, order):
    return Process(pid, at, bt, pr, order)


def segs(result):
    return [(s.pid, s.start, s.end) for s in result.segments]


TEXTBOOK = [P("P1", 0, 10, 3, 0), P("P2", 0, 1, 1, 1), P("P3", 0, 2, 4, 2), P("P4", 0, 1, 5, 3), P("P5", 0, 5, 2, 4)]
MIXED = [P("P1", 0, 8, 3, 0), P("P2", 1, 4, 1, 1), P("P3", 2, 9, 4, 2), P("P4", 3, 5, 2, 3), P("P5", 4, 2, 1, 4)]


class TestOracleCases(unittest.TestCase):
    def test_tc01_textbook_nonpreemptive(self):
        r = schedule(TEXTBOOK, Config(preemptive=False))
        self.assertEqual(segs(r), [("P2", 0, 1), ("P5", 1, 6), ("P1", 6, 16), ("P3", 16, 18), ("P4", 18, 19)])
        self.assertAlmostEqual(r.summary.avg_waiting, 8.2)
        self.assertAlmostEqual(r.summary.avg_turnaround, 12.0)

    def test_tc02_textbook_preemptive_equals_nonpreemptive_when_all_arrive_at_0(self):
        a = schedule(TEXTBOOK, Config(preemptive=False))
        b = schedule(TEXTBOOK, Config(preemptive=True))
        self.assertEqual(segs(a), segs(b))
        self.assertEqual(b.summary.preemptions, 0)

    def test_tc03_mixed_nonpreemptive(self):
        r = schedule(MIXED, Config(preemptive=False))
        self.assertEqual(segs(r), [("P1", 0, 8), ("P2", 8, 12), ("P5", 12, 14), ("P4", 14, 19), ("P3", 19, 28)])
        self.assertEqual({x.pid: x.waiting for x in r.results}, {"P1": 0, "P2": 7, "P3": 17, "P4": 11, "P5": 8})
        self.assertAlmostEqual(r.summary.avg_waiting, 8.6)
        self.assertEqual(r.summary.context_switches, 4)

    def test_tc04_mixed_preemptive(self):
        r = schedule(MIXED, Config(preemptive=True))
        self.assertEqual(segs(r), [("P1", 0, 1), ("P2", 1, 5), ("P5", 5, 7), ("P4", 7, 12), ("P1", 12, 19), ("P3", 19, 28)])
        self.assertEqual({x.pid: x.waiting for x in r.results}, {"P1": 11, "P2": 0, "P3": 17, "P4": 4, "P5": 1})
        self.assertEqual({x.pid: x.response for x in r.results}, {"P1": 0, "P2": 0, "P3": 17, "P4": 4, "P5": 1})
        self.assertAlmostEqual(r.summary.avg_waiting, 6.6)
        self.assertEqual(r.summary.preemptions, 1)
        self.assertEqual(r.summary.context_switches, 5)

    def test_tc05_equal_priority_does_not_preempt(self):
        r = schedule([P("A", 0, 5, 2, 0), P("B", 1, 2, 2, 1)], Config(preemptive=True))
        self.assertEqual(segs(r), [("A", 0, 5), ("B", 5, 7)])
        self.assertEqual(r.summary.preemptions, 0)

    def test_tc06_tie_break_arrival_vs_pid(self):
        data = [P("P2", 0, 5, 3, 0), P("P9", 1, 2, 1, 1), P("P3", 2, 2, 1, 2)]
        by_arrival = schedule(data, Config(tie_break=TIE_ARRIVAL))
        by_pid = schedule(data, Config(tie_break=TIE_PID))
        self.assertEqual(segs(by_arrival), [("P2", 0, 5), ("P9", 5, 7), ("P3", 7, 9)])
        self.assertEqual(segs(by_pid), [("P2", 0, 5), ("P3", 5, 7), ("P9", 7, 9)])

    def test_tc07_same_arrival_same_priority_uses_input_order(self):
        data = [P("P1", 0, 4, 2, 0), P("P2", 1, 3, 1, 1), P("P3", 1, 2, 1, 2), P("P4", 2, 2, 1, 3), P("P5", 0, 1, 2, 4)]
        self.assertEqual(segs(schedule(data, Config(False))),
                         [("P1", 0, 4), ("P2", 4, 7), ("P3", 7, 9), ("P4", 9, 11), ("P5", 11, 12)])
        self.assertEqual(segs(schedule(data, Config(True))),
                         [("P1", 0, 1), ("P2", 1, 4), ("P3", 4, 6), ("P4", 6, 8), ("P1", 8, 11), ("P5", 11, 12)])

    def test_tc08_idle_gap(self):
        r = schedule([P("P1", 2, 3, 1, 0), P("P2", 10, 2, 1, 1)], Config())
        self.assertEqual(segs(r), [(IDLE, 0, 2), ("P1", 2, 5), (IDLE, 5, 10), ("P2", 10, 12)])
        self.assertEqual(r.summary.makespan, 10)
        self.assertEqual(r.summary.idle_time, 5)
        self.assertAlmostEqual(r.summary.cpu_utilization, 50.0)

    def test_tc09_single_process(self):
        r = schedule([P("X", 3, 4, 7, 0)], Config(True))
        self.assertEqual(segs(r), [(IDLE, 0, 3), ("X", 3, 7)])
        self.assertEqual(r.results[0].waiting, 0)
        self.assertEqual(r.summary.context_switches, 0)

    def test_tc10_empty_input(self):
        r = schedule([], Config())
        self.assertEqual(r.segments, [])
        self.assertEqual(r.summary.n, 0)

    def test_tc11_higher_number_rule_mirrors_lower(self):
        mirrored = [P(p.pid, p.arrival, p.burst, 10 - p.priority, p.order) for p in MIXED]
        for pre in (False, True):
            a = schedule(MIXED, Config(pre, LOWER_IS_HIGHER))
            b = schedule(mirrored, Config(pre, HIGHER_IS_HIGHER))
            self.assertEqual(segs(a), segs(b))

    def test_tc12_arrival_at_completion_time(self):
        r = schedule([P("A", 0, 3, 5, 0), P("B", 3, 2, 1, 1), P("C", 0, 4, 4, 2)], Config(False))
        self.assertEqual(segs(r), [("C", 0, 4), ("B", 4, 6), ("A", 6, 9)])


class TestStarvationAndAging(unittest.TestCase):
    def stream(self):
        data = [P("H1", 0, 3, 1, 0), P("L", 1, 3, 9, 1)]
        data += [P(f"H{i}", (i - 1) * 3, 3, 1, i) for i in range(2, 13)]
        return data

    def test_tc13_starvation_without_aging(self):
        for pre in (False, True):
            r = schedule(self.stream(), Config(pre, starvation_threshold=30))
            low = next(x for x in r.results if x.pid == "L")
            self.assertEqual(low.first_start, 36)
            self.assertEqual(low.waiting, 35)
            self.assertTrue(low.starved)

    def test_tc14_aging_prevents_starvation(self):
        for pre in (False, True):
            r = schedule(self.stream(), Config(pre, aging_interval=2, starvation_threshold=30))
            low = next(x for x in r.results if x.pid == "L")
            self.assertLess(low.waiting, 35)
            self.assertFalse(low.starved)
            self.assertTrue(any(e.event == "AGING" and e.pid == "L" for e in r.trace))

    def test_tc15_aging_can_trigger_preemption(self):
        data = [P("LONG", 0, 20, 3, 0), P("W", 1, 2, 5, 1)]
        r = schedule(data, Config(True, aging_interval=2))
        self.assertTrue(any(e.event == "PREEMPT" and e.pid == "LONG" for e in r.trace))
        w = next(x for x in r.results if x.pid == "W")
        self.assertEqual(w.first_start, 7)


class TestInvariantsAgainstTickOracle(unittest.TestCase):
    def random_set(self, rng, n, max_at=30, max_bt=10, max_pr=6):
        return [P(f"P{i + 1}", rng.randint(0, max_at), rng.randint(1, max_bt), rng.randint(0, max_pr), i) for i in range(n)]

    def check_invariants(self, data, r):
        total = {p.pid: 0 for p in data}
        prev_end = 0
        for s in r.segments:
            self.assertEqual(s.start, prev_end)
            self.assertGreater(s.end, s.start)
            prev_end = s.end
            if s.pid != IDLE:
                total[s.pid] += s.length
        for p in data:
            self.assertEqual(total[p.pid], p.burst)
        for x in r.results:
            self.assertGreaterEqual(x.waiting, 0)
            self.assertLessEqual(x.response, x.waiting)
            self.assertEqual(x.turnaround, x.waiting + x.burst)
        if not r.config.preemptive:
            self.assertEqual(r.summary.preemptions, 0)
            busy = [s.pid for s in r.segments if s.pid != IDLE]
            self.assertEqual(len(busy), len(set(busy)))

    def test_tc16_random_matches_tick_oracle(self):
        rng = random.Random(20261216)
        for trial in range(400):
            data = self.random_set(rng, rng.randint(1, 12))
            pre = trial % 2 == 1
            rule = LOWER_IS_HIGHER if trial % 3 else HIGHER_IS_HIGHER
            tie = TIE_ARRIVAL if trial % 5 else TIE_PID
            aging = 0 if trial % 4 else rng.randint(1, 4)
            r = schedule(data, Config(pre, rule, tie, aging))
            comp, first, timeline = tick_oracle(data, pre, rule == LOWER_IS_HIGHER, tie, aging)
            expanded = [s.pid for s in r.segments for _ in range(s.length)]
            with self.subTest(trial=trial):
                self.assertEqual(expanded, timeline)
                self.assertEqual({x.pid: x.completion for x in r.results}, comp)
                self.assertEqual({x.pid: x.first_start for x in r.results}, first)
                self.check_invariants(data, r)

    def test_tc17_compare_returns_both_variants(self):
        a, b = compare(MIXED, Config(aging_interval=0))
        self.assertFalse(a.config.preemptive)
        self.assertTrue(b.config.preemptive)
        self.assertLessEqual(b.summary.avg_response, a.summary.avg_response)


class TestStress(unittest.TestCase):
    def test_tc18_stress_large_input(self):
        rng = random.Random(7)
        data = [P(f"P{i}", rng.randint(0, 20000), rng.randint(1, 20), rng.randint(0, 9), i) for i in range(3000)]
        for pre in (False, True):
            r = schedule(data, Config(pre))
            self.assertEqual(r.summary.n, 3000)
            self.assertEqual(r.summary.busy_time, sum(p.burst for p in data))

    def test_tc19_stress_same_arrival_burst(self):
        data = [P(f"P{i}", 0, 1, i % 10, i) for i in range(2000)]
        r = schedule(data, Config(True, aging_interval=5))
        self.assertEqual(r.summary.makespan, 2000)
        self.assertEqual(r.summary.preemptions, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
