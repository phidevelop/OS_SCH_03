from dataclasses import dataclass, field
from typing import List, Optional

LOWER_IS_HIGHER = "lower"
HIGHER_IS_HIGHER = "higher"

TIE_ARRIVAL = "arrival"
TIE_PID = "pid"

IDLE = "IDLE"


@dataclass(frozen=True)
class Process:
    pid: str
    arrival: int
    burst: int
    priority: int
    order: int = 0


@dataclass(frozen=True)
class Config:
    preemptive: bool = False
    priority_rule: str = LOWER_IS_HIGHER
    tie_break: str = TIE_ARRIVAL
    aging_interval: int = 0
    starvation_threshold: int = 0

    @property
    def aging(self) -> bool:
        return self.aging_interval > 0

    @property
    def name(self) -> str:
        base = "Preemptive" if self.preemptive else "Non-preemptive"
        return f"{base} + Aging({self.aging_interval})" if self.aging else base


@dataclass
class Segment:
    pid: str
    start: int
    end: int

    @property
    def length(self) -> int:
        return self.end - self.start


@dataclass
class TraceEvent:
    time: int
    event: str
    pid: str
    detail: str
    ready_queue: str
    running: str


@dataclass
class ProcessResult:
    pid: str
    arrival: int
    burst: int
    priority: int
    final_priority: int
    first_start: int
    completion: int
    turnaround: int
    waiting: int
    response: int
    preempted: int
    starved: bool


@dataclass
class Summary:
    algorithm: str
    n: int
    makespan: int
    busy_time: int
    idle_time: int
    avg_waiting: float
    avg_turnaround: float
    avg_response: float
    max_waiting: int
    std_waiting: float
    throughput: float
    cpu_utilization: float
    context_switches: int
    preemptions: int
    starved_count: int


@dataclass
class ScheduleResult:
    config: Config
    segments: List[Segment] = field(default_factory=list)
    trace: List[TraceEvent] = field(default_factory=list)
    results: List[ProcessResult] = field(default_factory=list)
    summary: Optional[Summary] = None

    def ready_at(self, time: int) -> str:
        snapshot = ""
        for ev in self.trace:
            if ev.time > time:
                break
            snapshot = ev.ready_queue
        return snapshot

    def running_at(self, time: int) -> str:
        for seg in self.segments:
            if seg.start <= time < seg.end:
                return seg.pid
        return IDLE
