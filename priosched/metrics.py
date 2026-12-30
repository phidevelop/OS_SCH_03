import math
from typing import List, Tuple

from .models import IDLE, ProcessResult, ScheduleResult, Summary


def build_results(result: ScheduleResult, states, dispatches: int, preemptions: int) -> Tuple[List[ProcessResult], Summary]:
    cfg = result.config
    rows: List[ProcessResult] = []
    for s in sorted(states, key=lambda x: x.proc.order):
        p = s.proc
        tat = s.completion - p.arrival
        wt = tat - p.burst
        rows.append(ProcessResult(
            pid=p.pid,
            arrival=p.arrival,
            burst=p.burst,
            priority=p.priority,
            final_priority=s.eff,
            first_start=s.first_start,
            completion=s.completion,
            turnaround=tat,
            waiting=wt,
            response=s.first_start - p.arrival,
            preempted=s.preempted,
            starved=cfg.starvation_threshold > 0 and wt > cfg.starvation_threshold,
        ))

    n = len(rows)
    if n == 0:
        return rows, Summary(cfg.name, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0.0, 0.0, 0.0, 0, 0, 0)

    first_arrival = min(r.arrival for r in rows)
    last_completion = max(r.completion for r in rows)
    span = last_completion - first_arrival
    busy = sum(seg.length for seg in result.segments if seg.pid != IDLE)
    waits = [r.waiting for r in rows]
    avg_w = sum(waits) / n
    std_w = math.sqrt(sum((w - avg_w) ** 2 for w in waits) / n)

    summary = Summary(
        algorithm=cfg.name,
        n=n,
        makespan=span,
        busy_time=busy,
        idle_time=span - busy,
        avg_waiting=avg_w,
        avg_turnaround=sum(r.turnaround for r in rows) / n,
        avg_response=sum(r.response for r in rows) / n,
        max_waiting=max(waits),
        std_waiting=std_w,
        throughput=n / span if span else 0.0,
        cpu_utilization=busy / span * 100 if span else 0.0,
        context_switches=max(0, dispatches - 1),
        preemptions=preemptions,
        starved_count=sum(1 for r in rows if r.starved),
    )
    return rows, summary
