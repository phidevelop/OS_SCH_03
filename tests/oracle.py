import re


def _natural(text):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", text)]


def tick_oracle(processes, preemptive, lower_better=True, tie_break="arrival", aging_interval=0):
    procs = sorted(processes, key=lambda p: (p.arrival, p.order))
    remaining = {p.pid: p.burst for p in procs}
    eff = {p.pid: p.priority for p in procs}
    waited = {p.pid: 0 for p in procs}
    first = {}
    completion = {}
    by_pid = {p.pid: p for p in procs}
    timeline = []
    ready = []
    running = None
    t = 0
    i = 0

    def key(pid):
        p = by_pid[pid]
        pk = eff[pid] if lower_better else -eff[pid]
        if tie_break == "arrival":
            return (pk, p.arrival, p.order)
        return (pk, _natural(pid), p.order)

    def pk(pid):
        return eff[pid] if lower_better else -eff[pid]

    while len(completion) < len(procs):
        while i < len(procs) and procs[i].arrival <= t:
            ready.append(procs[i].pid)
            i += 1
        if running is not None and preemptive and ready:
            best = min(ready, key=key)
            if pk(best) < pk(running):
                ready.append(running)
                running = None
        if running is None and ready:
            running = min(ready, key=key)
            ready.remove(running)
            first.setdefault(running, t)
        timeline.append(running or "IDLE")
        if running is not None:
            remaining[running] -= 1
        for pid in ready:
            waited[pid] += 1
            if aging_interval:
                steps = waited[pid] // aging_interval
                p = by_pid[pid].priority
                eff[pid] = max(0, p - steps) if lower_better else p + steps
        t += 1
        if running is not None and remaining[running] == 0:
            completion[running] = t
            running = None
    return completion, first, timeline
