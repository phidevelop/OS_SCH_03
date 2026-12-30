import argparse
import csv
import os
import platform
import random
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from priosched import Config, Process, schedule


def workload(n: int, seed: int, load: float = 1.0):
    rng = random.Random(seed)
    bursts = [rng.randint(1, 20) for _ in range(n)]
    horizon = max(1, int(sum(bursts) / load))
    return [Process(f"P{i + 1}", rng.randint(0, horizon), bursts[i], rng.randint(0, 9), i) for i in range(n)]


def measure(procs, cfg, trace, repeat):
    times = []
    result = None
    for _ in range(repeat):
        t0 = time.perf_counter()
        result = schedule(procs, cfg, record_trace=trace)
        times.append((time.perf_counter() - t0) * 1000)
    return statistics.median(times), result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", default="100,500,1000,2000,5000")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--out", default=os.path.join(ROOT, "output", "performance.csv"))
    args = parser.parse_args()

    sizes = [int(s) for s in args.sizes.split(",")]
    variants = [
        ("Non-preemptive", False, 0, False),
        ("Preemptive", True, 0, False),
        ("Non-preemptive + Aging(5)", False, 5, False),
        ("Preemptive + Aging(5)", True, 5, False),
        ("Preemptive (có trace)", True, 0, True),
    ]
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    rows = []
    print(f"Python {platform.python_version()} | {platform.processor() or platform.machine()} | seed={args.seed} | repeat={args.repeat}")
    print(f"{'n':>6} {'variant':<28} {'ms':>10} {'avgWT':>10} {'maxWT':>8} {'CS':>7} {'preempt':>8}")
    for n in sizes:
        procs = workload(n, args.seed + n)
        for label, pre, aging, trace in variants:
            ms, r = measure(procs, Config(pre, aging_interval=aging), trace, args.repeat)
            s = r.summary
            rows.append([n, label, f"{ms:.2f}", f"{s.avg_waiting:.2f}", s.max_waiting, f"{s.std_waiting:.2f}",
                         s.context_switches, s.preemptions, f"{s.cpu_utilization:.2f}", len(r.trace)])
            print(f"{n:>6} {label:<28} {ms:>10.2f} {s.avg_waiting:>10.2f} {s.max_waiting:>8} {s.context_switches:>7} {s.preemptions:>8}")
    with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# python={platform.python_version()}; machine={platform.machine()}; seed={args.seed}; repeat={args.repeat}; load=1.0\n")
        w = csv.writer(f)
        w.writerow(["n", "variant", "time_ms_median", "avg_waiting", "max_waiting", "std_waiting",
                    "context_switches", "preemptions", "cpu_utilization", "trace_events"])
        w.writerows(rows)
    print(f"Đã ghi {args.out}")


if __name__ == "__main__":
    main()
