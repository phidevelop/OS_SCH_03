import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List, Optional

from .csv_io import InputError, build_process, export_results, load_csv, save_input, settings_to_config
from .models import HIGHER_IS_HIGHER, IDLE, LOWER_IS_HIGHER, TIE_ARRIVAL, TIE_PID, Config, Process, ScheduleResult
from .scheduler import compare, schedule

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INPUT_DIR = os.path.join(ROOT, "input")
OUTPUT_DIR = os.path.join(ROOT, "output")

PALETTE = ["#4E79A7", "#F28E2B", "#59A14F", "#E15759", "#76B7B2", "#EDC948",
           "#B07AA1", "#FF9DA7", "#9C755F", "#2F9E9E", "#8CD17D", "#D37295"]
IDLE_COLOR = "#D9D9D9"
CURSOR_COLOR = "#C00000"

MODE_COMPARE = "compare"
MODE_NP = "np"
MODE_P = "p"

TIE_LABELS = {TIE_ARRIVAL: "Arrival sớm hơn → chạy trước", TIE_PID: "PID tăng dần (P2 < P10)"}


def _font(size=10, bold=False):
    family = "Segoe UI" if sys.platform.startswith("win") else "DejaVu Sans"
    return (family, size, "bold") if bold else (family, size)


class GanttCanvas(ttk.Frame):
    ROW_H = 46
    TOP = 28
    LEFT = 150

    def __init__(self, master, on_click):
        super().__init__(master)
        self.canvas = tk.Canvas(self, background="white", highlightthickness=0, height=220)
        xbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=xbar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        xbar.grid(row=1, column=0, sticky="ew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.results: List[ScheduleResult] = []
        self.colors: Dict[str, str] = {}
        self.scale = 20.0
        self.end_time = 0
        self.on_click = on_click
        self.canvas.bind("<Configure>", lambda e: self.redraw())
        self.canvas.bind("<Button-1>", self._clicked)

    def set_results(self, results: List[ScheduleResult], colors: Dict[str, str]):
        self.results = results
        self.colors = colors
        self.end_time = max((r.segments[-1].end for r in results if r.segments), default=0)
        self.redraw()

    def _x(self, t: float) -> float:
        return self.LEFT + t * self.scale

    def redraw(self, cursor: Optional[int] = None):
        c = self.canvas
        c.delete("all")
        if not self.results or self.end_time == 0:
            c.create_text(20, 20, anchor="nw", text="Chưa có kết quả. Nhập dữ liệu rồi bấm ▶ Chạy mô phỏng.", font=_font(10))
            return
        width = max(c.winfo_width(), 600)
        self.scale = max(3.0, min(48.0, (width - self.LEFT - 30) / self.end_time))
        total_w = self._x(self.end_time) + 30
        total_h = self.TOP + len(self.results) * (self.ROW_H + 26) + 20
        c.configure(scrollregion=(0, 0, total_w, total_h), height=max(220, total_h))

        step = 1
        for candidate in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000):
            if candidate * self.scale >= 28:
                step = candidate
                break
        for t in range(0, self.end_time + 1, step):
            x = self._x(t)
            c.create_line(x, self.TOP - 6, x, total_h - 16, fill="#EEEEEE")
            c.create_text(x, self.TOP - 14, text=str(t), font=_font(8), fill="#555555")

        for row, res in enumerate(self.results):
            y = self.TOP + row * (self.ROW_H + 26) + 14
            c.create_text(10, y + self.ROW_H / 2, anchor="w", text=res.config.name, font=_font(9, True), width=self.LEFT - 16)
            for seg in res.segments:
                x0, x1 = self._x(seg.start), self._x(seg.end)
                color = IDLE_COLOR if seg.pid == IDLE else self.colors.get(seg.pid, "#999999")
                c.create_rectangle(x0, y, x1, y + self.ROW_H, fill=color, outline="white", width=1)
                if x1 - x0 >= 22:
                    c.create_text((x0 + x1) / 2, y + self.ROW_H / 2, text=seg.pid,
                                  font=_font(9, True), fill="#333333" if seg.pid == IDLE else "white")
            for ev in res.trace:
                if ev.event == "PREEMPT":
                    x = self._x(ev.time)
                    c.create_polygon(x - 5, y - 9, x + 5, y - 9, x, y - 1, fill=CURSOR_COLOR, outline="")
            avg = res.summary
            c.create_text(self.LEFT, y + self.ROW_H + 11, anchor="w", font=_font(8), fill="#444444",
                          text=f"Avg WT = {avg.avg_waiting:.2f} | Avg TAT = {avg.avg_turnaround:.2f} | "
                               f"Avg RT = {avg.avg_response:.2f} | Context switch = {avg.context_switches} | "
                               f"Preemption = {avg.preemptions} (▼)")

        if cursor is not None:
            x = self._x(cursor)
            c.create_line(x, self.TOP - 6, x, total_h - 16, fill=CURSOR_COLOR, width=2, dash=(4, 2))
            c.create_text(x + 4, total_h - 14, anchor="w", text=f"t = {cursor}", fill=CURSOR_COLOR, font=_font(9, True))

    def _clicked(self, event):
        if not self.results:
            return
        t = round((self.canvas.canvasx(event.x) - self.LEFT) / self.scale)
        self.on_click(max(0, min(self.end_time, t)))


class BarChart(tk.Canvas):
    METRICS = [("avg_waiting", "Avg Waiting"), ("avg_turnaround", "Avg Turnaround"),
               ("avg_response", "Avg Response"), ("max_waiting", "Max Waiting")]

    def __init__(self, master):
        super().__init__(master, background="white", highlightthickness=0, height=260)
        self.results: List[ScheduleResult] = []
        self.bind("<Configure>", lambda e: self.redraw())

    def set_results(self, results):
        self.results = results
        self.redraw()

    def redraw(self):
        self.delete("all")
        if not self.results:
            return
        w, h = max(self.winfo_width(), 500), max(self.winfo_height(), 240)
        top, bottom, left = 30, 40, 50
        vmax = max(max(getattr(r.summary, k) for r in self.results) for k, _ in self.METRICS) or 1
        group_w = (w - left - 20) / len(self.METRICS)
        bar_w = min(46, group_w / (len(self.results) + 1))
        colors = ["#4E79A7", "#E15759"]
        for i, (key, label) in enumerate(self.METRICS):
            gx = left + i * group_w + (group_w - bar_w * len(self.results)) / 2
            for j, r in enumerate(self.results):
                v = getattr(r.summary, key)
                bh = (h - top - bottom) * v / vmax
                x0 = gx + j * bar_w
                self.create_rectangle(x0, h - bottom - bh, x0 + bar_w - 4, h - bottom, fill=colors[j % 2], outline="")
                self.create_text(x0 + (bar_w - 4) / 2, h - bottom - bh - 8, text=f"{v:.1f}", font=_font(8))
            self.create_text(left + i * group_w + group_w / 2, h - bottom + 14, text=label, font=_font(9))
        self.create_line(left, h - bottom, w - 10, h - bottom, fill="#888888")
        for j, r in enumerate(self.results):
            self.create_rectangle(left + j * 230, 8, left + j * 230 + 12, 20, fill=colors[j % 2], outline="")
            self.create_text(left + j * 230 + 18, 14, anchor="w", text=r.config.name, font=_font(9))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("OS_SCH_03 – Priority Scheduling: Non-preemptive vs Preemptive")
        self.geometry("1360x840")
        self.minsize(1100, 700)
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        elif "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", rowheight=22, font=_font(9))
        style.configure("Treeview.Heading", font=_font(9, True))
        style.configure("Run.TButton", font=_font(10, True))

        self.processes: List[Process] = []
        self.results: List[ScheduleResult] = []
        self.colors: Dict[str, str] = {}
        self.current_time = 0
        self.playing = False

        self.var_rule = tk.StringVar(value=LOWER_IS_HIGHER)
        self.var_tie = tk.StringVar(value=TIE_LABELS[TIE_ARRIVAL])
        self.var_aging_on = tk.BooleanVar(value=False)
        self.var_aging = tk.StringVar(value="5")
        self.var_starve = tk.StringVar(value="30")
        self.var_mode = tk.StringVar(value=MODE_COMPARE)
        self.var_status = tk.StringVar(value="Sẵn sàng. Mở một file CSV trong thư mục input/ hoặc nhập tiến trình thủ công.")

        self._build()
        self.report_callback_exception = self._on_error
        sample = os.path.join(INPUT_DIR, "02_mixed_arrival.csv")
        if os.path.exists(sample):
            self._load_file(sample)

    def _build(self):
        ttk.Label(self, textvariable=self.var_status, anchor="w", relief="sunken", padding=(6, 2)).pack(fill="x", side="bottom")
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=6, pady=6)
        body.columnconfigure(2, weight=1)
        body.rowconfigure(0, weight=1)
        left = ttk.Frame(body, width=400)
        left.grid(row=0, column=0, sticky="ns")
        left.pack_propagate(False)
        ttk.Separator(body, orient="vertical").grid(row=0, column=1, sticky="ns", padx=6)
        right = ttk.Frame(body)
        right.grid(row=0, column=2, sticky="nsew")
        self._build_input(left)
        self._build_output(right)

    def _build_input(self, parent):
        bar = ttk.Frame(parent)
        bar.pack(fill="x", pady=(0, 4))
        ttk.Button(bar, text="Mở CSV…", command=self.open_csv).pack(side="left")
        ttk.Button(bar, text="Lưu CSV…", command=self.save_csv).pack(side="left", padx=4)
        ttk.Button(bar, text="Xóa hết", command=self.clear_all).pack(side="left")
        samples = sorted(f for f in os.listdir(INPUT_DIR) if f.endswith(".csv")) if os.path.isdir(INPUT_DIR) else []
        self.sample_box = ttk.Combobox(parent, values=samples, state="readonly")
        self.sample_box.set("Chọn file mẫu trong input/ …")
        self.sample_box.pack(fill="x", pady=(0, 6))
        self.sample_box.bind("<<ComboboxSelected>>", lambda e: self._load_file(os.path.join(INPUT_DIR, self.sample_box.get())))

        box = ttk.LabelFrame(parent, text="Danh sách tiến trình", padding=4)
        box.pack(fill="both", expand=True)
        cols = ("pid", "arrival", "burst", "priority")
        self.proc_tree = ttk.Treeview(box, columns=cols, show="headings", height=4, selectmode="browse")
        for col, title in zip(cols, ("PID", "Arrival", "Burst", "Priority")):
            self.proc_tree.heading(col, text=title)
            self.proc_tree.column(col, width=70, anchor="center")
        ybar = ttk.Scrollbar(box, orient="vertical", command=self.proc_tree.yview)
        self.proc_tree.configure(yscrollcommand=ybar.set)
        self.proc_tree.pack(side="left", fill="both", expand=True)
        ybar.pack(side="right", fill="y")
        self.proc_tree.bind("<<TreeviewSelect>>", self._fill_form)

        form = ttk.Frame(parent, padding=(0, 6))
        form.pack(fill="x")
        self.entries = {}
        for i, (key, label) in enumerate((("pid", "PID"), ("arrival", "Arrival"), ("burst", "Burst"), ("priority", "Priority"))):
            ttk.Label(form, text=label).grid(row=0, column=i, sticky="w")
            e = ttk.Entry(form, width=9)
            e.grid(row=1, column=i, padx=2)
            self.entries[key] = e
        btns = ttk.Frame(parent)
        btns.pack(fill="x")
        ttk.Button(btns, text="Thêm / Cập nhật", command=self.add_or_update).pack(side="left")
        ttk.Button(btns, text="Xóa dòng chọn", command=self.delete_selected).pack(side="left", padx=4)

        opt = ttk.LabelFrame(parent, text="Tham số thuật toán", padding=6)
        opt.pack(fill="x", pady=6)
        row = ttk.Frame(opt)
        row.pack(fill="x")
        ttk.Label(row, text="Priority:").pack(side="left")
        ttk.Radiobutton(row, text="Số nhỏ = ưu tiên cao", value=LOWER_IS_HIGHER, variable=self.var_rule).pack(side="left", padx=4)
        ttk.Radiobutton(row, text="Số lớn = ưu tiên cao", value=HIGHER_IS_HIGHER, variable=self.var_rule).pack(side="left")
        row = ttk.Frame(opt)
        row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text="Tie-breaking:").pack(side="left")
        ttk.Combobox(row, textvariable=self.var_tie, values=list(TIE_LABELS.values()), state="readonly", width=28).pack(side="left", padx=4)
        row = ttk.Frame(opt)
        row.pack(fill="x", pady=(4, 0))
        ttk.Checkbutton(row, text="Bật aging: chờ mỗi", variable=self.var_aging_on).pack(side="left")
        ttk.Spinbox(row, from_=1, to=1000, textvariable=self.var_aging, width=5).pack(side="left", padx=4)
        ttk.Label(row, text="đơn vị → +1 bậc").pack(side="left")
        row = ttk.Frame(opt)
        row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text="Đánh dấu starvation khi WT >").pack(side="left")
        ttk.Spinbox(row, from_=0, to=100000, textvariable=self.var_starve, width=6).pack(side="left", padx=4)
        ttk.Label(row, text="(0 = tắt)").pack(side="left")

        mode = ttk.LabelFrame(parent, text="Chế độ chạy", padding=6)
        mode.pack(fill="x")
        for text, value in (("So sánh cả hai biến thể", MODE_COMPARE), ("Chỉ Non-preemptive", MODE_NP), ("Chỉ Preemptive", MODE_P)):
            ttk.Radiobutton(mode, text=text, value=value, variable=self.var_mode).pack(anchor="w")

        run = ttk.Frame(parent, padding=(0, 8))
        run.pack(fill="x")
        ttk.Button(run, text="▶  Chạy mô phỏng", style="Run.TButton", command=self.run).pack(side="left", fill="x", expand=True)
        ttk.Button(run, text="Xuất kết quả CSV…", command=self.export).pack(side="left", padx=(6, 0))

    def _build_output(self, parent):
        nb = ttk.Notebook(parent)
        nb.pack(fill="both", expand=True)
        self.notebook = nb

        tab1 = ttk.Frame(nb, padding=6)
        nb.add(tab1, text="Gantt & chạy từng bước")
        self.gantt = GanttCanvas(tab1, self.set_time)
        self.gantt.pack(fill="x")
        ctrl = ttk.Frame(tab1, padding=(0, 6))
        ctrl.pack(fill="x")
        ttk.Button(ctrl, text="⏮", width=3, command=lambda: self.set_time(0)).pack(side="left")
        ttk.Button(ctrl, text="◀", width=3, command=lambda: self.step_event(-1)).pack(side="left")
        self.play_btn = ttk.Button(ctrl, text="▶ Chạy", width=8, command=self.toggle_play)
        self.play_btn.pack(side="left", padx=2)
        ttk.Button(ctrl, text="▶|", width=3, command=lambda: self.step_event(1)).pack(side="left")
        ttk.Button(ctrl, text="⏭", width=3, command=lambda: self.set_time(self.gantt.end_time)).pack(side="left")
        self.slider = ttk.Scale(ctrl, from_=0, to=1, orient="horizontal", command=lambda v: self.set_time(int(float(v)), False))
        self.slider.pack(side="left", fill="x", expand=True, padx=8)
        self.time_label = ttk.Label(ctrl, text="t = 0", width=10, font=_font(10, True))
        self.time_label.pack(side="left")
        ttk.Label(tab1, text="Mẹo: bấm vào biểu đồ Gantt để nhảy tới thời điểm đó; ◀ / ▶| nhảy theo từng sự kiện.",
                  foreground="#666666").pack(anchor="w")
        self.state_text = tk.Text(tab1, height=14, wrap="word", font=_font(10), relief="flat", background="#FAFAFA")
        self.state_text.pack(fill="both", expand=True, pady=(4, 0))
        self.state_text.tag_configure("h", font=_font(10, True), foreground="#1F3864")
        self.state_text.tag_configure("ev", foreground="#7F3F00")

        tab2 = ttk.Frame(nb, padding=6)
        nb.add(tab2, text="Kết quả từng tiến trình")
        cols = ("algo", "pid", "at", "bt", "pr", "fpr", "start", "ct", "tat", "wt", "rt", "pre", "starve")
        heads = ("Thuật toán", "PID", "AT", "BT", "Priority", "Priority cuối", "Bắt đầu", "CT", "TAT", "WT", "RT", "Bị preempt", "Starvation")
        self.res_tree = ttk.Treeview(tab2, columns=cols, show="headings")
        for col, head in zip(cols, heads):
            self.res_tree.heading(col, text=head)
            self.res_tree.column(col, width=200 if col == "algo" else 62, anchor="w" if col == "algo" else "center")
        self.res_tree.tag_configure("starved", background="#FDE2E2")
        self.res_tree.tag_configure("sep", background="#EEF3FA")
        self.res_tree.pack(fill="both", expand=True)
        ttk.Label(tab2, text="TAT = CT − AT   |   WT = TAT − BT   |   RT = thời điểm chạy lần đầu − AT", foreground="#444444").pack(anchor="w", pady=4)

        tab3 = ttk.Frame(nb, padding=6)
        nb.add(tab3, text="So sánh")
        self.cmp_tree = ttk.Treeview(tab3, columns=("metric", "a", "b"), show="headings", height=14)
        self.cmp_tree.heading("metric", text="Chỉ số")
        self.cmp_tree.column("metric", width=260)
        self.cmp_tree.pack(fill="x")
        self.chart = BarChart(tab3)
        self.chart.pack(fill="both", expand=True, pady=6)
        self.comment = tk.Text(tab3, height=7, wrap="word", font=_font(10), relief="flat", background="#FAFAFA")
        self.comment.pack(fill="x")

        tab4 = ttk.Frame(nb, padding=6)
        nb.add(tab4, text="Trace sự kiện")
        top = ttk.Frame(tab4)
        top.pack(fill="x")
        ttk.Label(top, text="Thuật toán:").pack(side="left")
        self.trace_choice = ttk.Combobox(top, state="readonly", width=34)
        self.trace_choice.pack(side="left", padx=4)
        self.trace_choice.bind("<<ComboboxSelected>>", lambda e: self._fill_trace())
        tcols = ("step", "time", "event", "pid", "running", "ready", "detail")
        theads = ("#", "t", "Sự kiện", "PID", "Đang chạy", "Ready queue (đã sắp theo ưu tiên)", "Chi tiết")
        self.trace_tree = ttk.Treeview(tab4, columns=tcols, show="headings")
        for col, head, w in zip(tcols, theads, (40, 40, 90, 60, 80, 260, 420)):
            self.trace_tree.heading(col, text=head)
            self.trace_tree.column(col, width=w, anchor="w" if col in ("ready", "detail") else "center")
        for ev, color in (("PREEMPT", "#FDE2E2"), ("DISPATCH", "#E8F4EA"), ("AGING", "#FFF5D6"), ("IDLE", "#EEEEEE")):
            self.trace_tree.tag_configure(ev, background=color)
        ybar = ttk.Scrollbar(tab4, orient="vertical", command=self.trace_tree.yview)
        self.trace_tree.configure(yscrollcommand=ybar.set)
        self.trace_tree.pack(side="left", fill="both", expand=True, pady=4)
        ybar.pack(side="right", fill="y", pady=4)
        self.trace_tree.bind("<<TreeviewSelect>>", self._trace_selected)

    def _on_error(self, exc, value, tb):
        messagebox.showerror("Lỗi", f"Đã xảy ra lỗi không mong muốn:\n{value}")

    def _status(self, text):
        self.var_status.set(text)

    def _refresh_processes(self):
        self.proc_tree.delete(*self.proc_tree.get_children())
        for p in self.processes:
            self.proc_tree.insert("", "end", iid=p.pid, values=(p.pid, p.arrival, p.burst, p.priority))
        self.colors = {p.pid: PALETTE[i % len(PALETTE)] for i, p in enumerate(self.processes)}

    def _apply_config(self, cfg: Config):
        self.var_rule.set(cfg.priority_rule)
        self.var_tie.set(TIE_LABELS[cfg.tie_break])
        self.var_aging_on.set(cfg.aging)
        if cfg.aging:
            self.var_aging.set(str(cfg.aging_interval))
        self.var_starve.set(str(cfg.starvation_threshold or 30))

    def _load_file(self, path):
        try:
            procs, settings = load_csv(path)
            cfg = settings_to_config(settings)
        except InputError as e:
            messagebox.showerror("CSV không hợp lệ", f"{os.path.basename(path)}:\n\n" + "\n".join(e.errors[:20]))
            self._status(f"Không nạp được {os.path.basename(path)}: {len(e.errors)} lỗi.")
            return
        self.processes = procs
        self._refresh_processes()
        if settings:
            self._apply_config(cfg)
        self._status(f"Đã nạp {len(procs)} tiến trình từ {os.path.basename(path)}.")
        self.run()

    def open_csv(self):
        path = filedialog.askopenfilename(initialdir=INPUT_DIR, filetypes=[("CSV", "*.csv"), ("Tất cả", "*.*")])
        if path:
            self._load_file(path)

    def save_csv(self):
        if not self.processes:
            messagebox.showinfo("Chưa có dữ liệu", "Danh sách tiến trình đang trống.")
            return
        cfg = self._config()
        if cfg is None:
            return
        path = filedialog.asksaveasfilename(initialdir=INPUT_DIR, defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if path:
            save_input(path, self.processes, cfg)
            self._status(f"Đã lưu {path}")

    def clear_all(self):
        self.processes = []
        self.results = []
        self._refresh_processes()
        self._show_results()
        self._status("Đã xóa toàn bộ tiến trình.")

    def _fill_form(self, _=None):
        sel = self.proc_tree.selection()
        if not sel:
            return
        values = self.proc_tree.item(sel[0], "values")
        for key, value in zip(("pid", "arrival", "burst", "priority"), values):
            self.entries[key].delete(0, "end")
            self.entries[key].insert(0, value)

    def add_or_update(self):
        raw = {k: e.get() for k, e in self.entries.items()}
        pid = raw["pid"].strip()
        existing = next((p for p in self.processes if p.pid == pid), None)
        seen = {p.pid: i + 1 for i, p in enumerate(self.processes) if p.pid != pid}
        errors: List[str] = []
        order = existing.order if existing else max((p.order for p in self.processes), default=-1) + 1
        proc = build_process(raw["pid"], raw["arrival"], raw["burst"], raw["priority"], order, 0, seen, errors)
        if proc is None:
            messagebox.showerror("Dữ liệu không hợp lệ", "\n".join(e.replace("Dòng 0: ", "") for e in errors))
            return
        if existing:
            self.processes = [proc if p.pid == pid else p for p in self.processes]
            self._status(f"Đã cập nhật {pid}.")
        else:
            self.processes.append(proc)
            self._status(f"Đã thêm {pid}.")
        self._refresh_processes()
        for e in self.entries.values():
            e.delete(0, "end")

    def delete_selected(self):
        sel = self.proc_tree.selection()
        if not sel:
            return
        self.processes = [p for p in self.processes if p.pid != sel[0]]
        self._refresh_processes()
        self._status(f"Đã xóa {sel[0]}.")

    def _config(self, preemptive=False) -> Optional[Config]:
        tie = TIE_ARRIVAL if self.var_tie.get() == TIE_LABELS[TIE_ARRIVAL] else TIE_PID
        try:
            aging = int(self.var_aging.get()) if self.var_aging_on.get() else 0
            starve = int(self.var_starve.get())
            if aging < 0 or starve < 0 or (self.var_aging_on.get() and aging == 0):
                raise ValueError
        except ValueError:
            messagebox.showerror("Tham số không hợp lệ", "Chu kỳ aging phải là số nguyên ≥ 1, ngưỡng starvation là số nguyên ≥ 0.")
            return None
        return Config(preemptive, self.var_rule.get(), tie, aging, starve)

    def run(self):
        if not self.processes:
            messagebox.showinfo("Chưa có dữ liệu", "Hãy nạp CSV hoặc thêm ít nhất 1 tiến trình.")
            return
        cfg = self._config()
        if cfg is None:
            return
        mode = self.var_mode.get()
        if mode == MODE_COMPARE:
            self.results = compare(self.processes, cfg)
        else:
            self.results = [schedule(self.processes, Config(mode == MODE_P, cfg.priority_rule, cfg.tie_break,
                                                            cfg.aging_interval, cfg.starvation_threshold))]
        self._show_results()
        self._status(f"Đã mô phỏng {len(self.processes)} tiến trình: " + " | ".join(
            f"{r.config.name}: Avg WT {r.summary.avg_waiting:.2f}" for r in self.results))

    def _show_results(self):
        self.playing = False
        self.play_btn.configure(text="▶ Chạy")
        self.gantt.set_results(self.results, self.colors)
        self.slider.configure(to=max(1, self.gantt.end_time))
        self._fill_result_table()
        self._fill_compare()
        names = [r.config.name for r in self.results]
        self.trace_choice.configure(values=names)
        if names:
            self.trace_choice.current(len(names) - 1)
        self._fill_trace()
        self.set_time(0)

    def _fill_result_table(self):
        t = self.res_tree
        t.delete(*t.get_children())
        for res in self.results:
            for r in res.results:
                t.insert("", "end", tags=("starved",) if r.starved else (), values=(
                    res.config.name, r.pid, r.arrival, r.burst, r.priority, r.final_priority, r.first_start,
                    r.completion, r.turnaround, r.waiting, r.response, r.preempted, "Có" if r.starved else ""))
            s = res.summary
            t.insert("", "end", tags=("sep",), values=(f"→ Trung bình ({res.config.name})", "", "", "", "", "", "", "",
                                                        f"{s.avg_turnaround:.2f}", f"{s.avg_waiting:.2f}", f"{s.avg_response:.2f}",
                                                        s.preemptions, s.starved_count))

    def _fill_compare(self):
        t = self.cmp_tree
        t.delete(*t.get_children())
        for i, col in enumerate(("a", "b")):
            name = self.results[i].config.name if i < len(self.results) else ""
            t.heading(col, text=name)
            t.column(col, width=220 if name else 0, anchor="center")
        rows = [
            ("Số tiến trình", "n", "{}"),
            ("Avg Waiting Time", "avg_waiting", "{:.2f}"),
            ("Avg Turnaround Time", "avg_turnaround", "{:.2f}"),
            ("Avg Response Time", "avg_response", "{:.2f}"),
            ("Max Waiting Time (dấu hiệu starvation)", "max_waiting", "{}"),
            ("Độ lệch chuẩn WT (fairness, càng nhỏ càng công bằng)", "std_waiting", "{:.2f}"),
            ("Throughput (tiến trình / đơn vị thời gian)", "throughput", "{:.4f}"),
            ("CPU utilization (%)", "cpu_utilization", "{:.2f}"),
            ("Makespan", "makespan", "{}"),
            ("Context switch", "context_switches", "{}"),
            ("Số lần preemption", "preemptions", "{}"),
            ("Số tiến trình bị starvation", "starved_count", "{}"),
        ]
        for label, key, fmt in rows:
            vals = [fmt.format(getattr(r.summary, key)) for r in self.results]
            t.insert("", "end", values=(label, *vals, *[""] * (2 - len(vals))))
        self.chart.set_results(self.results)
        self.comment.delete("1.0", "end")
        self.comment.insert("1.0", self._commentary())

    def _commentary(self) -> str:
        if len(self.results) < 2:
            if not self.results:
                return ""
            s = self.results[0].summary
            return (f"{s.algorithm}: Avg WT {s.avg_waiting:.2f}, Avg RT {s.avg_response:.2f}, Max WT {s.max_waiting}. "
                    "Chọn chế độ 'So sánh cả hai biến thể' để xem nhận xét so sánh.")
        a, b = self.results[0].summary, self.results[1].summary

        def change(x, y):
            pct = f" ({(y - x) / x * 100:+.0f}%)" if x else ""
            if x == y:
                return f"không đổi ({x:.2f})"
            if y < x:
                return f"giảm từ {x:.2f} xuống {y:.2f}{pct}"
            return f"tăng từ {x:.2f} lên {y:.2f}{pct}"

        lines = [
            f"• Response time trung bình: Preemptive {change(a.avg_response, b.avg_response)} so với Non-preemptive — "
            "tiến trình ưu tiên cao được chiếm CPU ngay khi đến.",
            f"• Waiting time trung bình: {change(a.avg_waiting, b.avg_waiting)}.",
            f"• Chi phí: context switch {a.context_switches} → {b.context_switches}, preemption {b.preemptions} lần "
            "(mỗi lần đều phải lưu/khôi phục PCB).",
            f"• Công bằng: Max WT {a.max_waiting} → {b.max_waiting}; tiến trình bị starvation: {a.starved_count} → {b.starved_count}.",
        ]
        if not self.results[0].config.aging and max(a.starved_count, b.starved_count) > 0:
            lines.append("• Có starvation: hãy bật Aging rồi chạy lại để thấy tiến trình ưu tiên thấp được phục vụ sớm hơn.")
        return "\n".join(lines)

    def _fill_trace(self):
        t = self.trace_tree
        t.delete(*t.get_children())
        idx = self.trace_choice.current()
        if idx < 0 or idx >= len(self.results):
            return
        for i, e in enumerate(self.results[idx].trace[:5000], 1):
            t.insert("", "end", iid=str(i), tags=(e.event,), values=(i, e.time, e.event, e.pid, e.running, e.ready_queue, e.detail))

    def _trace_selected(self, _=None):
        sel = self.trace_tree.selection()
        if sel:
            self.set_time(int(self.trace_tree.item(sel[0], "values")[1]))

    def _event_times(self) -> List[int]:
        return sorted({e.time for r in self.results for e in r.trace} | {self.gantt.end_time})

    def step_event(self, direction: int):
        times = self._event_times()
        if not times:
            return
        if direction > 0:
            nxt = next((t for t in times if t > self.current_time), times[-1])
        else:
            nxt = next((t for t in reversed(times) if t < self.current_time), 0)
        self.set_time(nxt)

    def toggle_play(self):
        self.playing = not self.playing
        self.play_btn.configure(text="⏸ Dừng" if self.playing else "▶ Chạy")
        if self.playing:
            if self.current_time >= self.gantt.end_time:
                self.set_time(0)
            self._tick()

    def _tick(self):
        if not self.playing:
            return
        if self.current_time >= self.gantt.end_time:
            self.playing = False
            self.play_btn.configure(text="▶ Chạy")
            return
        self.set_time(self.current_time + 1)
        self.after(max(60, int(6000 / max(1, self.gantt.end_time))), self._tick)

    def set_time(self, t: int, move_slider: bool = True):
        self.current_time = t
        self.time_label.configure(text=f"t = {t}")
        if move_slider:
            self.slider.set(t)
        self.gantt.redraw(cursor=t if self.results else None)
        self._describe_state(t)

    def _describe_state(self, t: int):
        txt = self.state_text
        txt.delete("1.0", "end")
        if not self.results:
            return
        for res in self.results:
            running = res.running_at(t)
            ready = res.ready_at(t)
            done = [r.pid for r in res.results if r.completion <= t]
            txt.insert("end", f"{res.config.name}  —  tại t = {t}\n", "h")
            txt.insert("end", f"   CPU đang chạy: {running}\n")
            txt.insert("end", f"   Ready queue (ưu tiên cao → thấp): {ready or '(trống)'}\n")
            txt.insert("end", f"   Đã hoàn thành: {', '.join(done) if done else '(chưa có)'}\n")
            events = [e for e in res.trace if e.time == t]
            for e in events:
                txt.insert("end", f"   • {e.event} {e.pid}: {e.detail}\n", "ev")
            txt.insert("end", "\n")

    def export(self):
        if not self.results:
            messagebox.showinfo("Chưa có kết quả", "Hãy chạy mô phỏng trước khi xuất.")
            return
        folder = filedialog.askdirectory(initialdir=OUTPUT_DIR, title="Chọn thư mục lưu kết quả")
        if not folder:
            return
        try:
            files = export_results(folder, self.results)
            save_input(os.path.join(folder, "input_used.csv"), self.processes, self.results[0].config)
        except OSError as e:
            messagebox.showerror("Không ghi được file", str(e))
            return
        messagebox.showinfo("Đã xuất", f"Đã ghi {len(files) + 1} file vào:\n{folder}")
        self._status(f"Đã xuất kết quả vào {folder}")


def main():
    App().mainloop()
