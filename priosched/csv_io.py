import csv
import os
import re
from dataclasses import asdict
from typing import Dict, List, Tuple

from .models import HIGHER_IS_HIGHER, LOWER_IS_HIGHER, TIE_ARRIVAL, TIE_PID, Config, Process, ScheduleResult

REQUIRED = ("pid", "arrival", "burst", "priority")
SETTING_KEYS = ("priority_rule", "tie_break", "aging_interval", "starvation_threshold")
PID_PATTERN = re.compile(r"^[A-Za-z0-9_\-]{1,20}$")


class InputError(Exception):
    def __init__(self, errors: List[str]):
        super().__init__("\n".join(errors))
        self.errors = errors


def _parse_int(value: str, field: str, line: int, minimum: int, errors: List[str]):
    text = (value or "").strip()
    if text == "":
        errors.append(f"Dòng {line}: thiếu giá trị '{field}'.")
        return None
    try:
        number = float(text)
    except ValueError:
        errors.append(f"Dòng {line}: '{field}' = '{text}' không phải số.")
        return None
    if not number.is_integer():
        errors.append(f"Dòng {line}: '{field}' = '{text}' phải là số nguyên.")
        return None
    number = int(number)
    if number < minimum:
        errors.append(f"Dòng {line}: '{field}' = {number} phải >= {minimum}.")
        return None
    return number


def build_process(pid_text, arrival_text, burst_text, priority_text, order: int, line_no: int,
                  seen: Dict[str, int], errors: List[str]):
    pid = (pid_text or "").strip()
    if not pid:
        errors.append(f"Dòng {line_no}: thiếu pid.")
        return None
    if not PID_PATTERN.match(pid):
        errors.append(f"Dòng {line_no}: pid '{pid}' chỉ gồm chữ, số, '_' hoặc '-', tối đa 20 ký tự.")
        return None
    if pid.upper() == "IDLE":
        errors.append(f"Dòng {line_no}: pid 'IDLE' là tên dành riêng.")
        return None
    if pid in seen:
        errors.append(f"Dòng {line_no}: pid '{pid}' bị trùng với dòng {seen[pid]}.")
        return None
    seen[pid] = line_no
    arrival = _parse_int(arrival_text, "arrival", line_no, 0, errors)
    burst = _parse_int(burst_text, "burst", line_no, 1, errors)
    priority = _parse_int(priority_text, "priority", line_no, 0, errors)
    if None in (arrival, burst, priority):
        return None
    return Process(pid, arrival, burst, priority, order)


def parse_settings(lines: List[str]) -> Dict[str, str]:
    settings: Dict[str, str] = {}
    for raw in lines:
        body = raw.lstrip("#").strip()
        if "=" in body:
            key, value = body.split("=", 1)
            key = key.strip().lower()
            if key in SETTING_KEYS:
                settings[key] = value.strip().lower()
    return settings


def settings_to_config(settings: Dict[str, str], preemptive: bool = False) -> Config:
    errors: List[str] = []
    rule = settings.get("priority_rule", LOWER_IS_HIGHER)
    if rule not in (LOWER_IS_HIGHER, HIGHER_IS_HIGHER):
        errors.append(f"priority_rule='{rule}' chỉ nhận 'lower' hoặc 'higher'.")
    tie = settings.get("tie_break", TIE_ARRIVAL)
    if tie not in (TIE_ARRIVAL, TIE_PID):
        errors.append(f"tie_break='{tie}' chỉ nhận 'arrival' hoặc 'pid'.")
    numbers = {}
    for key in ("aging_interval", "starvation_threshold"):
        value = settings.get(key, "0")
        if not value.isdigit():
            errors.append(f"{key}='{value}' phải là số nguyên >= 0.")
            value = "0"
        numbers[key] = int(value)
    if errors:
        raise InputError(errors)
    return Config(preemptive, rule, tie, numbers["aging_interval"], numbers["starvation_threshold"])


def parse_rows(text: str) -> Tuple[List[Process], Dict[str, str]]:
    all_lines = text.lstrip("﻿").splitlines()
    comment_lines = [l for l in all_lines if l.strip().startswith("#")]
    data_lines = [(i + 1, l) for i, l in enumerate(all_lines) if l.strip() and not l.strip().startswith("#")]
    settings = parse_settings(comment_lines)

    if not data_lines:
        raise InputError(["File rỗng: cần dòng tiêu đề pid,arrival,burst,priority và ít nhất 1 tiến trình."])

    header_line, header_text = data_lines[0]
    header = [h.strip().lower() for h in next(csv.reader([header_text]))]
    missing = [c for c in REQUIRED if c not in header]
    if missing:
        raise InputError([f"Dòng {header_line}: thiếu cột {', '.join(missing)}. Tiêu đề bắt buộc: pid,arrival,burst,priority."])

    pos = {name: header.index(name) for name in REQUIRED}
    errors: List[str] = []
    processes: List[Process] = []
    seen = {}
    for order, (line_no, line) in enumerate(data_lines[1:]):
        cells = next(csv.reader([line]))
        if len(cells) < len(header):
            cells += [""] * (len(header) - len(cells))
        proc = build_process(cells[pos["pid"]], cells[pos["arrival"]], cells[pos["burst"]], cells[pos["priority"]],
                             order, line_no, seen, errors)
        if proc is not None:
            processes.append(proc)

    if errors:
        raise InputError(errors)
    if not processes:
        raise InputError(["Không có tiến trình hợp lệ nào trong file."])
    return processes, settings


def load_csv(path: str) -> Tuple[List[Process], Dict[str, str]]:
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            text = f.read()
    except UnicodeDecodeError:
        raise InputError(["File không phải UTF-8. Hãy lưu CSV với mã hóa UTF-8."])
    except OSError as e:
        raise InputError([f"Không đọc được file: {e}"])
    return parse_rows(text)


def save_input(path: str, processes: List[Process], config: Config) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(f"# priority_rule={config.priority_rule}\n")
        f.write(f"# tie_break={config.tie_break}\n")
        f.write(f"# aging_interval={config.aging_interval}\n")
        f.write(f"# starvation_threshold={config.starvation_threshold}\n")
        w = csv.writer(f)
        w.writerow(REQUIRED)
        for p in sorted(processes, key=lambda x: x.order):
            w.writerow([p.pid, p.arrival, p.burst, p.priority])


def _slug(result: ScheduleResult) -> str:
    return "preemptive" if result.config.preemptive else "nonpreemptive"


def export_results(folder: str, results: List[ScheduleResult]) -> List[str]:
    os.makedirs(folder, exist_ok=True)
    written: List[str] = []
    for res in results:
        slug = _slug(res)
        path = os.path.join(folder, f"{slug}_processes.csv")
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["pid", "arrival", "burst", "priority", "final_priority", "first_start", "completion",
                        "turnaround", "waiting", "response", "preempted", "starved"])
            for r in res.results:
                w.writerow([r.pid, r.arrival, r.burst, r.priority, r.final_priority, r.first_start, r.completion,
                            r.turnaround, r.waiting, r.response, r.preempted, int(r.starved)])
        written.append(path)

        path = os.path.join(folder, f"{slug}_gantt.csv")
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["pid", "start", "end", "length"])
            for s in res.segments:
                w.writerow([s.pid, s.start, s.end, s.length])
        written.append(path)

        path = os.path.join(folder, f"{slug}_trace.csv")
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["step", "time", "event", "pid", "running_after", "ready_queue_after", "detail"])
            for i, e in enumerate(res.trace, 1):
                w.writerow([i, e.time, e.event, e.pid, e.running, e.ready_queue, e.detail])
        written.append(path)

    path = os.path.join(folder, "summary.csv")
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        if results:
            cfg = results[0].config
            f.write(f"# priority_rule={cfg.priority_rule}; tie_break={cfg.tie_break}; "
                    f"aging_interval={cfg.aging_interval}; starvation_threshold={cfg.starvation_threshold}\n")
            fields = list(asdict(results[0].summary).keys())
            w.writerow(fields)
            for res in results:
                row = asdict(res.summary)
                w.writerow([f"{v:.4f}" if isinstance(v, float) else v for v in row.values()])
    written.append(path)
    return written
