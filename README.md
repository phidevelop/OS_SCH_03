# OS_SCH_03 – Priority Scheduling: Non-preemptive và Preemptive

Ứng dụng desktop (GUI) mô phỏng giải thuật lập lịch CPU theo độ ưu tiên (Priority Scheduling) ở hai biến thể **không độc quyền (non-preemptive)** và **độc quyền (preemptive)**; hỗ trợ khai báo priority, tie-breaking, phát hiện starvation, chống starvation bằng aging, so sánh hai biến thể trên cùng bộ dữ liệu và trực quan hóa bằng Gantt chart chạy từng bước.

- Môn: Hệ điều hành – Bài tập lập trình giải thuật
- Mã đề tài: **OS_SCH_03**
- Ngôn ngữ: **Python 3.10+**, GUI **Tkinter** (có sẵn trong bộ cài Python cho Windows, không cần cài thêm thư viện)

## 1. Cài đặt và chạy

### Yêu cầu
- Windows 10/11 (đã thử thêm trên Linux).
- Python 3.10 trở lên, tải tại https://www.python.org/downloads/ — khi cài **tích chọn "tcl/tk and IDLE"** (mặc định đã bật) và "Add python.exe to PATH".

### Chạy ứng dụng GUI
```bat
git clone <link-repo>
cd OS_SCH_03
python main.py
```
Ứng dụng tự nạp `input/02_mixed_arrival.csv` và chạy sẵn để xem ngay.

### Chạy không cần GUI (tái lập kết quả, chấm điểm)
```bat
python cli.py input\02_mixed_arrival.csv
python cli.py input\06_starvation_with_aging.csv --out output\aging_demo
```

### Chạy kiểm thử và đo hiệu năng
```bat
python -m unittest discover -s tests -v
python bench\benchmark.py
python bench\benchmark.py --sizes 100,1000,10000 --repeat 5
```

## 2. Cách dùng GUI

| Khu vực | Chức năng |
|---|---|
| Mở CSV / chọn file mẫu | Nạp tiến trình (và tham số nếu có) từ thư mục `input/` |
| Bảng tiến trình + form | Thêm / sửa / xóa tiến trình thủ công; bấm 1 dòng để sửa |
| Tham số thuật toán | Quy ước priority, tie-breaking, aging, ngưỡng starvation |
| Chế độ chạy | So sánh cả hai / chỉ Non-preemptive / chỉ Preemptive |
| Tab **Gantt & chạy từng bước** | Gantt 2 biến thể cùng trục thời gian, dấu ▼ = preemption; thanh trượt, nút ◀ ▶| nhảy theo sự kiện, ▶ Chạy tự động; bấm vào Gantt để xem trạng thái CPU / ready queue tại thời điểm đó |
| Tab **Kết quả từng tiến trình** | CT, TAT, WT, RT, số lần bị preempt, priority cuối (sau aging), tô đỏ tiến trình starvation |
| Tab **So sánh** | Bảng 12 chỉ số + biểu đồ cột + nhận xét tự động |
| Tab **Trace sự kiện** | Toàn bộ sự kiện ARRIVE / DISPATCH / PREEMPT / AGING / COMPLETE / IDLE kèm ready queue; bấm 1 dòng để nhảy Gantt tới thời điểm đó |
| Xuất kết quả CSV | Ghi 8 file CSV (xem mục 4) vào thư mục chọn |

## 3. Định dạng CSV đầu vào

```csv
# priority_rule=lower
# tie_break=arrival
# aging_interval=0
# starvation_threshold=30
pid,arrival,burst,priority
P1,0,8,3
P2,1,4,1
```

| Cột | Kiểu | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `pid` | chuỗi | duy nhất, chữ/số/`_`/`-`, ≤ 20 ký tự, khác `IDLE` | Mã tiến trình |
| `arrival` | số nguyên | ≥ 0 | Thời điểm đến (Arrival Time) |
| `burst` | số nguyên | ≥ 1 | Thời gian dùng CPU (Burst Time) |
| `priority` | số nguyên | ≥ 0 | Độ ưu tiên |

- Tiêu đề không phân biệt hoa thường, thứ tự cột tùy ý; mã hóa UTF-8.
- Dòng bắt đầu bằng `#` là tham số (không bắt buộc), giúp tái lập đúng cấu hình:

| Tham số | Giá trị | Mặc định | Ý nghĩa |
|---|---|---|---|
| `priority_rule` | `lower` / `higher` | `lower` | `lower`: số nhỏ = ưu tiên cao (như giáo trình Silberschatz) |
| `tie_break` | `arrival` / `pid` | `arrival` | Khi cùng priority: đến trước chạy trước (rồi theo thứ tự nhập) hoặc PID tăng dần tự nhiên |
| `aging_interval` | số nguyên ≥ 0 | `0` (tắt) | Cứ chờ đủ N đơn vị trong ready queue thì tăng 1 bậc ưu tiên |
| `starvation_threshold` | số nguyên ≥ 0 | `0` (tắt) | Đánh dấu starvation nếu waiting time > ngưỡng |

Mọi dòng lỗi đều được báo kèm số dòng (pid trùng, số âm, burst = 0, chữ thay vì số, số thập phân, thiếu cột, file rỗng).

### File mẫu trong `input/`
| File | Mục đích kiểm thử |
|---|---|
| `01_textbook_all_arrive_0.csv` | Ví dụ giáo trình [Silberschatz], mọi tiến trình đến lúc 0 → hai biến thể cho kết quả giống nhau |
| `02_mixed_arrival.csv` | Đến lệch nhau → có preemption |
| `03_tie_priority.csv` | Nhiều tiến trình cùng priority, cùng arrival |
| `04_idle_gap.csv` | CPU rảnh (IDLE) giữa các tiến trình |
| `05_starvation.csv` | Dòng tiến trình ưu tiên cao liên tục → L bị starvation (chờ 35) |
| `06_starvation_with_aging.csv` | Cùng dữ liệu, bật aging = 2 → L chỉ chờ 17 |
| `07_higher_number_is_higher.csv` | Quy ước số lớn = ưu tiên cao |
| `invalid_*.csv` | Input rỗng / thiếu cột / giá trị sai để kiểm tra xử lý lỗi |

## 4. Kết quả đầu ra (`output/`)
Với mỗi biến thể (`nonpreemptive_`, `preemptive_`):
- `*_processes.csv`: pid, arrival, burst, priority, final_priority, first_start, completion, turnaround, waiting, response, preempted, starved
- `*_gantt.csv`: các đoạn Gantt (pid, start, end, length), `IDLE` là CPU rảnh
- `*_trace.csv`: từng sự kiện kèm tiến trình đang chạy và ready queue sau sự kiện

Và chung: `summary.csv` (12 chỉ số so sánh), `input_used.csv` (dữ liệu + tham số đã dùng để tái lập). `output/performance.csv` là kết quả đo hiệu năng.

## 5. Quy tắc mô phỏng (tóm tắt)
- Thời gian rời rạc theo đơn vị nguyên, mô phỏng hướng sự kiện (event-driven); context switch không tốn thời gian (chỉ đếm số lần).
- Chọn tiến trình có khóa nhỏ nhất: `(priority hiệu lực, arrival, thứ tự nhập)` hoặc `(priority hiệu lực, PID tự nhiên, thứ tự nhập)`.
- **Non-preemptive**: chỉ chọn lại khi CPU rảnh (tiến trình hiện tại kết thúc).
- **Preemptive**: khi có tiến trình mới đến (hoặc được aging) với priority **tốt hơn hẳn** tiến trình đang chạy thì ngắt; cùng priority **không** ngắt.
- Tại cùng một thời điểm: cập nhật aging → hoàn thành → nạp tiến trình mới đến → kiểm tra preemption → dispatch.
- **Aging**: priority hiệu lực = priority gốc tăng 1 bậc cho mỗi `aging_interval` đơn vị đã chờ trong ready queue (cộng dồn, không reset; với quy ước `lower` thì không nhỏ hơn 0). Tiến trình đang chạy không bị aging.
- Công thức: `TAT = CT − AT`, `WT = TAT − BT`, `RT = thời điểm chạy lần đầu − AT`, `Throughput = n / (CT_max − AT_min)`, `CPU utilization = busy / (CT_max − AT_min)`.

## 6. Cấu trúc thư mục
```
OS_SCH_03/
├─ main.py                  # chạy GUI
├─ cli.py                   # chạy dòng lệnh, xuất CSV
├─ priosched/
│  ├─ models.py             # Process, Config, Segment, TraceEvent, kết quả
│  ├─ scheduler.py          # lõi thuật toán (không phụ thuộc GUI)
│  ├─ metrics.py            # tính chỉ số
│  ├─ csv_io.py             # đọc/kiểm tra/ghi CSV
│  └─ gui.py                # giao diện Tkinter
├─ tests/
│  ├─ oracle.py             # oracle độc lập mô phỏng từng đơn vị thời gian
│  ├─ test_scheduler.py     # 19 test thuật toán (oracle tính tay, biên, tie, aging, stress)
│  └─ test_csv_io.py        # 11 test đọc/ghi CSV và xử lý lỗi
├─ bench/benchmark.py       # đo hiệu năng nhiều kích thước dữ liệu
├─ input/                   # CSV mẫu
├─ output/                  # kết quả mẫu và performance.csv
├─ docs/                    # bảng kiểm thử, kế hoạch 8 tuần, kịch bản video, khai báo AI
└─ report/                  # báo cáo .docx
```

## 7. Giới hạn
- Là **mô phỏng** (simulation), không can thiệp bộ lập lịch thật của Windows.
- Một CPU, không có I/O burst, context switch tốn 0 đơn vị thời gian.
- Thời gian là số nguyên. Chọn tiến trình bằng quét tuyến tính O(k) với k là kích thước ready queue (để aging thay đổi priority dễ dàng).
- GUI hiển thị tối đa 5.000 dòng trace; file CSV xuất ra đầy đủ.
