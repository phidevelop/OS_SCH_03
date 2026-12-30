import heapq
import re
from typing import Iterable, List, Optional

from .metrics import build_results
from .models import (
    IDLE,
    LOWER_IS_HIGHER,
    TIE_ARRIVAL,
    Config,
    Process,
    ScheduleResult,
    Segment,
    TraceEvent,
)


SNAPSHOT_LIMIT = 12


def natural_key(text: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", text)]


class _State:
    __slots__ = ("proc", "remaining", "waited", "eff", "first_start", "completion", "preempted", "pid_key")

    def __init__(self, proc: Process):
        self.proc = proc
        self.remaining = proc.burst
        self.waited = 0
        self.eff = proc.priority
        self.first_start: Optional[int] = None
        self.completion: Optional[int] = None
        self.preempted = 0
        self.pid_key = natural_key(proc.pid)


class PriorityScheduler:
    def __init__(self, config: Config):
        self.config = config
        self.lower_better = config.priority_rule == LOWER_IS_HIGHER

    def _prio_key(self, s: _State) -> int:
        return s.eff if self.lower_better else -s.eff

    def _key(self, s: _State):
        if self.config.tie_break == TIE_ARRIVAL:
            return (self._prio_key(s), s.proc.arrival, s.proc.order)
        return (self._prio_key(s), s.pid_key, s.proc.order)

    def _aged_priority(self, s: _State) -> int:
        steps = s.waited // self.config.aging_interval
        if self.lower_better:
            return max(0, s.proc.priority - steps)
        return s.proc.priority + steps

    def _next_aging_time(self, s: _State, now: int) -> Optional[int]:
        if self.lower_better and s.eff == 0:
            return None
        interval = self.config.aging_interval
        target = (s.waited // interval + 1) * interval
        return now + (target - s.waited)

    def _snapshot(self, ready: List[_State]) -> str:
        top = heapq.nsmallest(SNAPSHOT_LIMIT, ready, key=self._key)
        text = " ".join(f"{s.proc.pid}({s.eff})" for s in top)
        hidden = len(ready) - len(top)
        return f"{text} …(+{hidden})" if hidden > 0 else text

    def run(self, processes: Iterable[Process], record_trace: bool = True) -> ScheduleResult:
        cfg = self.config
        procs = sorted(processes, key=lambda p: (p.arrival, p.order))
        result = ScheduleResult(config=cfg)
        if not procs:
            result.summary = build_results(result, [], 0, 0)[1]
            return result

        states = [_State(p) for p in procs]
        n = len(states)
        time = 0
        idx = 0
        done = 0
        ready: List[_State] = []
        running: Optional[_State] = None
        dispatches = 0
        preemptions = 0
        segments = result.segments
        trace = result.trace

        def log(t: int, event: str, pid: str, detail: str):
            if not record_trace:
                return
            trace.append(TraceEvent(t, event, pid, detail, self._snapshot(ready), running.proc.pid if running else IDLE))

        def admit():
            nonlocal idx
            while idx < n and states[idx].proc.arrival <= time:
                s = states[idx]
                ready.append(s)
                idx += 1
                log(time, "ARRIVE", s.proc.pid, f"burst={s.proc.burst}, priority={s.proc.priority}")

        while done < n:
            admit()
            if running is None:
                if not ready:
                    nxt = states[idx].proc.arrival
                    segments.append(Segment(IDLE, time, nxt))
                    log(time, "IDLE", IDLE, f"CPU rảnh đến t={nxt}")
                    time = nxt
                    continue
                running = min(ready, key=self._key)
                ready.remove(running)
                if running.first_start is None:
                    running.first_start = time
                dispatches += 1
                segments.append(Segment(running.proc.pid, time, time))
                log(time, "DISPATCH", running.proc.pid, f"chọn priority={running.eff}, còn lại={running.remaining}")

            candidates = [time + running.remaining]
            if idx < n:
                candidates.append(states[idx].proc.arrival)
            if cfg.aging:
                for s in ready:
                    t_age = self._next_aging_time(s, time)
                    if t_age is not None:
                        candidates.append(t_age)
            t_next = min(candidates)
            delta = t_next - time

            running.remaining -= delta
            segments[-1].end = t_next
            for s in ready:
                s.waited += delta
            time = t_next

            if cfg.aging:
                for s in ready:
                    new_eff = self._aged_priority(s)
                    if new_eff != s.eff:
                        old = s.eff
                        s.eff = new_eff
                        log(time, "AGING", s.proc.pid, f"priority {old} -> {new_eff} (đã chờ {s.waited})")

            if running.remaining == 0:
                running.completion = time
                finished = running
                running = None
                done += 1
                log(time, "COMPLETE", finished.proc.pid, f"hoàn thành tại t={time}")

            admit()

            if running is not None and cfg.preemptive and ready:
                best = min(ready, key=self._key)
                if self._prio_key(best) < self._prio_key(running):
                    victim = running
                    victim.preempted += 1
                    preemptions += 1
                    ready.append(victim)
                    running = None
                    log(time, "PREEMPT", victim.proc.pid,
                        f"{best.proc.pid}(priority={best.eff}) ưu tiên hơn {victim.proc.pid}(priority={victim.eff}), còn lại={victim.remaining}")

        result.results, result.summary = build_results(result, states, dispatches, preemptions)
        return result


def schedule(processes: Iterable[Process], config: Config, record_trace: bool = True) -> ScheduleResult:
    return PriorityScheduler(config).run(processes, record_trace)


def compare(processes: Iterable[Process], base: Config) -> List[ScheduleResult]:
    procs = list(processes)
    return [
        schedule(procs, Config(False, base.priority_rule, base.tie_break, base.aging_interval, base.starvation_threshold)),
        schedule(procs, Config(True, base.priority_rule, base.tie_break, base.aging_interval, base.starvation_threshold)),
    ]
