import argparse
import os
import sys

from priosched import compare
from priosched.csv_io import InputError, export_results, load_csv, save_input, settings_to_config


def main():
    parser = argparse.ArgumentParser(description="Chạy Priority Scheduling không cần GUI và xuất CSV.")
    parser.add_argument("input", help="Đường dẫn file CSV đầu vào")
    parser.add_argument("--out", help="Thư mục xuất (mặc định output/<tên file>)")
    args = parser.parse_args()

    try:
        procs, settings = load_csv(args.input)
        cfg = settings_to_config(settings)
    except InputError as e:
        print("Input không hợp lệ:")
        for err in e.errors:
            print("  -", err)
        sys.exit(1)

    name = os.path.splitext(os.path.basename(args.input))[0]
    out = args.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", name)
    results = compare(procs, cfg)
    export_results(out, results)
    save_input(os.path.join(out, "input_used.csv"), procs, cfg)

    for r in results:
        s = r.summary
        gantt = " | ".join(f"{g.pid} {g.start}-{g.end}" for g in r.segments)
        print(f"\n== {s.algorithm} ==")
        print(f"Gantt: {gantt}")
        print(f"Avg WT={s.avg_waiting:.2f}  Avg TAT={s.avg_turnaround:.2f}  Avg RT={s.avg_response:.2f}  "
              f"Max WT={s.max_waiting}  CS={s.context_switches}  Preempt={s.preemptions}  Starved={s.starved_count}")
    print(f"\nĐã xuất kết quả vào {out}")


if __name__ == "__main__":
    main()
