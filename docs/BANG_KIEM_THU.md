# Bảng kiểm thử – OS_SCH_03

Chạy lại: `python -m unittest discover -s tests -v` (log mẫu: `docs/test_log.txt`).
Quy ước: số nhỏ = ưu tiên cao, tie-break = arrival, không aging (trừ khi ghi rõ).

## A. Test đúng đắn có oracle tính tay

| Mã | Loại | Input | Expected (tính tay) | Actual | Kết quả |
|---|---|---|---|---|---|
| TC01 | Thường (giáo trình) | `01_textbook_all_arrive_0.csv`, NP | Gantt P2 0-1, P5 1-6, P1 6-16, P3 16-18, P4 18-19; Avg WT 8,2; Avg TAT 12,0 | Giống expected | Đạt |
| TC02 | Biên | Cùng dữ liệu, P | Mọi tiến trình đến lúc 0 → không có preemption, Gantt giống NP | 0 preemption, Gantt giống | Đạt |
| TC03 | Thường | `02_mixed_arrival.csv`, NP | Gantt P1 0-8, P2 8-12, P5 12-14, P4 14-19, P3 19-28; WT = 0, 7, 17, 11, 8; Avg WT 8,6; CS 4 | Giống expected | Đạt |
| TC04 | Preemption | `02_mixed_arrival.csv`, P | Gantt P1 0-1, P2 1-5, P5 5-7, P4 7-12, P1 12-19, P3 19-28; WT = 11, 0, 17, 4, 1; RT = 0, 0, 17, 4, 1; Avg WT 6,6; 1 preemption; CS 5 | Giống expected | Đạt |
| TC05 | Dễ sai | A(0,5,pr2), B(1,2,pr2), P | Cùng priority **không** ngắt: A 0-5, B 5-7 | Giống expected | Đạt |
| TC06 | Tie | P2(0,5,3), P9(1,2,1), P3(2,2,1) | tie=arrival: P9 trước P3; tie=pid: P3 trước P9 | Giống expected | Đạt |
| TC07 | Tie | `03_tie_priority.csv` | NP: P1 0-4, P2 4-7, P3 7-9, P4 9-11, P5 11-12; P: P1 0-1, P2 1-4, P3 4-6, P4 6-8, P1 8-11, P5 11-12 | Giống expected | Đạt |
| TC08 | Biên (IDLE) | P1(2,3,1), P2(10,2,1) | IDLE 0-2, P1 2-5, IDLE 5-10, P2 10-12; idle = 5; CPU util 50 % | Giống expected | Đạt |
| TC09 | Biên | 1 tiến trình X(3,4,7) | IDLE 0-3, X 3-7; WT 0; CS 0 | Giống expected | Đạt |
| TC10 | Biên | Danh sách rỗng | Không có đoạn Gantt, n = 0, không crash | Giống expected | Đạt |
| TC11 | Quy ước | Đảo priority (10 − p) + rule=higher | Gantt giống hệt rule=lower | Giống expected | Đạt |
| TC12 | Dễ sai | B đến đúng lúc C kết thúc | C 0-4, B 4-6, A 6-9 (B được xét ngay tại t=4) | Giống expected | Đạt |
| TC13 | Starvation | `05_starvation.csv` | L bắt đầu t=36, WT 35 > 30 → starved (cả 2 biến thể) | Giống expected | Đạt |
| TC14 | Aging | `06_starvation_with_aging.csv` | WT của L < 35, không starved, có sự kiện AGING của L | NP: WT 17; P: WT 20 | Đạt |
| TC15 | Aging + preemption | LONG(0,20,3), W(1,2,5), aging 2, P | W: 5→4 (t=3), →3 (t=5), →2 (t=7) tốt hơn 3 → ngắt LONG tại t=7 | W chạy lúc 7, có PREEMPT LONG | Đạt |

## B. Test đối chiếu với oracle độc lập

| Mã | Mô tả | Kết quả |
|---|---|---|
| TC16 | 400 bộ dữ liệu ngẫu nhiên (1–12 tiến trình), xen kẽ NP/P, rule lower/higher, tie arrival/pid, aging 0–4. So sánh **từng đơn vị thời gian** của Gantt, CT và thời điểm chạy đầu với `tests/oracle.py` (mô phỏng tick-by-tick, viết độc lập với lõi event-driven). Kiểm thêm bất biến: tổng thời gian chạy = burst, đoạn Gantt liền mạch, WT ≥ 0, RT ≤ WT, TAT = WT + BT, NP không có preemption | 400/400 khớp |
| TC17 | `compare()` trả đúng 2 biến thể, RT của P ≤ NP trên bộ 02 | Đạt |

## C. Stress test

| Mã | Mô tả | Kết quả |
|---|---|---|
| TC18 | 3.000 tiến trình ngẫu nhiên, cả NP và P | Không lỗi, tổng busy = tổng burst |
| TC19 | 2.000 tiến trình đến cùng lúc, burst 1, P + aging 5 | Makespan 2.000, 0 preemption |

## D. Kiểm thử input rỗng / không hợp lệ

| Mã | Input | Expected | Kết quả |
|---|---|---|---|
| TC20 | `02_mixed_arrival.csv` | Đọc đủ 5 tiến trình | Đạt |
| TC21 | `06_starvation_with_aging.csv` | Đọc tham số `aging_interval=2`, `starvation_threshold=30` | Đạt |
| TC22 | `invalid_empty.csv` | Báo "File rỗng" | Đạt |
| TC23 | `invalid_missing_column.csv` | Báo thiếu cột priority | Đạt |
| TC24 | `invalid_values.csv` | Báo đủ 5 lỗi kèm số dòng: pid trùng, arrival âm, burst = 0, "abc", 2.5 | Đạt |
| TC25 | Chỉ có dòng tiêu đề | Báo lỗi | Đạt |
| TC26 | `priority_rule=max`, `aging_interval=-2` | Báo lỗi tham số | Đạt |
| TC27 | Tiêu đề hoa/thường, đổi thứ tự cột | Đọc đúng | Đạt |
| TC28 | pid = `IDLE` | Báo tên dành riêng | Đạt |
| TC29 | Lưu rồi đọc lại | Dữ liệu và tham số giống hệt | Đạt |
| TC30 | Xuất kết quả | Đủ 7 file, `preemptive_gantt.csv` dòng đầu `P1,0,1,1` | Đạt |

**Tổng: 30/30 test đạt.**
