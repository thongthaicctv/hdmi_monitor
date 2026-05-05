# HDMI → USB Signal Monitor

Phần mềm giám sát 16 nguồn tín hiệu HDMI qua cổng USB, phân tích video/audio
realtime, cảnh báo mất tín hiệu, ghi log CSV và xuất báo cáo PDF/JSON.

---

## Cài đặt

### Yêu cầu
- Python 3.10+
- Windows / macOS / Linux

### Bước 1 — Tạo môi trường ảo (khuyến nghị)
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### Bước 2 — Cài thư viện
```bash
pip install -r requirements.txt
```

### Bước 3 — Chạy
```bash
python main.py
```

---

## Cấu trúc thư mục

```
hdmi_monitor/
├── main.py                  # Entry point
├── requirements.txt
├── core/
│   ├── __init__.py
│   └── signal_engine.py     # Engine xử lý 16 nguồn + ghi log CSV
├── ui/
│   ├── __init__.py
│   ├── main_window.py       # Cửa sổ chính
│   ├── source_card.py       # Card hiển thị mỗi nguồn HDMI
│   ├── alert_panel.py       # Panel log cảnh báo
│   └── report_dialog.py     # Dialog xuất báo cáo
└── logs/                    # CSV log tự động tạo khi chạy
```

---

## Tính năng

### Giám sát
| Tính năng | Mô tả |
|---|---|
| 16 nguồn HDMI | HDMI-01 → HDMI-16, mỗi nguồn ánh xạ USB1–USB16 |
| 4 nhóm | Group A/B/C/D (mỗi nhóm 4 kênh), bật/tắt theo nhóm |
| Trạng thái tín hiệu | LIVE / WEAK / LOST / IDLE |
| Phân tích Video | FPS, độ phân giải, bitrate (Mbps), tổng frame, frame dropped |
| Phân tích Audio | Mức tín hiệu, sample rate, số kênh, cảnh báo clipping |
| Sparkline | Biểu đồ lịch sử bitrate và audio realtime |
| VU Meter | 2 kênh L/R với màu cảnh báo |

### Cảnh báo
| Loại | Mô tả |
|---|---|
| error | Mất tín hiệu hoàn toàn |
| warn | Tín hiệu suy yếu, audio clipping |
| info | Tín hiệu phục hồi |

### Giao diện
- **Card view** — hiển thị đầy đủ thông tin từng nguồn
- **Bộ lọc** — All / Active / Lost / Degraded
- **Số cột** — 2 / 4 / 8 cột
- **Group toggle** — bật/tắt cả nhóm một click
- **All ON / All OFF** — điều khiển toàn bộ nguồn

### Log & Báo cáo
| Định dạng | Nội dung |
|---|---|
| CSV (tự động) | Ghi liên tục mỗi 5 giây và khi có sự kiện |
| JSON | Tóm tắt phiên, chi tiết 16 nguồn, lịch sử cảnh báo |
| PDF | Báo cáo in ấn với bảng thống kê, trạng thái nguồn, log cảnh báo |

---

## Tích hợp phần cứng thật

Thay phần mô phỏng trong `core/signal_engine.py` tại `_update_video()` và
`_update_audio()` bằng dữ liệu thực từ:

```python
# Ví dụ đọc từ V4L2 (Linux) qua subprocess
import subprocess
result = subprocess.run(
    ["v4l2-ctl", "--device", f"/dev/video{source_id}", "--get-fmt-video"],
    capture_output=True, text=True
)
# Parse kết quả để lấy fps, resolution...
```

Hoặc dùng thư viện `opencv-python`:
```python
import cv2
cap = cv2.VideoCapture(source_id)  # USB device index
fps = cap.get(cv2.CAP_PROP_FPS)
width  = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
```

---

## Log file

File CSV được tạo tự động tại `logs/session_YYYYMMDD_HHMMSS.csv` mỗi khi
khởi động chương trình. Các cột:

```
timestamp, source, usb_port, signal,
fps, resolution, bitrate_mbps, frames_total,
frames_dropped, audio_level, audio_clipping,
uptime_sec, alert_kind, alert_message
```
