"""
core/signal_engine.py
Quản lý trạng thái 16 nguồn tín hiệu HDMI + ghi log
"""
import random
import time
import csv
import json
import os
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import List, Optional
from PyQt6.QtCore import QObject, pyqtSignal, QTimer


SIGNAL_GOOD     = "good"
SIGNAL_DEGRADED = "degraded"
SIGNAL_LOST     = "lost"
SIGNAL_NONE     = "none"

SIGNAL_COLOR = {
    SIGNAL_GOOD:     "#00ff88",
    SIGNAL_DEGRADED: "#ffaa00",
    SIGNAL_LOST:     "#ff3355",
    SIGNAL_NONE:     "#334455",
}

SIGNAL_LABEL = {
    SIGNAL_GOOD:     "LIVE",
    SIGNAL_DEGRADED: "WEAK",
    SIGNAL_LOST:     "LOST",
    SIGNAL_NONE:     "IDLE",
}

RESOLUTIONS = ["3840×2160", "1920×1080", "1280×720", "720×480"]
GROUP_NAMES  = ["A", "B", "C", "D"]


@dataclass
class VideoStats:
    fps:      int   = 0
    res:      str   = "1920×1080"
    bitrate:  float = 0.0   # Mbps
    frames:   int   = 0
    dropped:  int   = 0


@dataclass
class AudioStats:
    level:       float = 0.0   # 0–100
    sample_rate: int   = 48000
    channels:    int   = 2
    clipping:    bool  = False


@dataclass
class AlertEntry:
    timestamp: str
    source:    str
    kind:      str   # "error" | "warn" | "info"
    message:   str


@dataclass
class SourceState:
    id:       int
    name:     str
    usb_port: str
    group:    int   # 0–3
    active:   bool  = False
    signal:   str   = SIGNAL_NONE

    video:    VideoStats = field(default_factory=VideoStats)
    audio:    AudioStats = field(default_factory=AudioStats)
    alerts:   List[AlertEntry] = field(default_factory=list)
    uptime:   int  = 0  # seconds

    # Circular history (last 60 samples)
    bitrate_history: List[float] = field(default_factory=lambda: [0.0] * 60)
    audio_history:   List[float] = field(default_factory=lambda: [0.0] * 60)


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class SignalEngine(QObject):
    """Phát sinh dữ liệu giả lập cho 16 nguồn và phát signals Qt."""

    # Qt signals
    source_updated  = pyqtSignal(int)          # id nguồn vừa cập nhật
    alert_fired     = pyqtSignal(str, str, str) # (source_name, kind, message)
    tick_done       = pyqtSignal()

    LOG_DIR = "logs"

    def __init__(self, num_sources: int = 16, parent=None):
        super().__init__(parent)
        self.num_sources = num_sources
        self.sources: List[SourceState] = self._init_sources()
        self._global_alerts: List[AlertEntry] = []

        os.makedirs(self.LOG_DIR, exist_ok=True)
        self._log_path = os.path.join(
            self.LOG_DIR,
            f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        self._init_log_file()

        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._tick)

    # ── Init ──────────────────────────────────────────────────────────────────
    def _init_sources(self) -> List[SourceState]:
        srcs = []
        for i in range(self.num_sources):
            s = SourceState(
                id=i,
                name=f"HDMI-{i+1:02d}",
                usb_port=f"USB{i+1}",
                group=i // 4,
                active=i < 4,
                signal=SIGNAL_GOOD if i < 4 else SIGNAL_NONE,
            )
            s.video.res = RESOLUTIONS[i % len(RESOLUTIONS)]
            srcs.append(s)
        return srcs

    # ── Log file ──────────────────────────────────────────────────────────────
    def _init_log_file(self):
        with open(self._log_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([
                "timestamp", "source", "usb_port", "signal",
                "fps", "resolution", "bitrate_mbps", "frames_total",
                "frames_dropped", "audio_level", "audio_clipping",
                "uptime_sec", "alert_kind", "alert_message"
            ])

    def _write_log(self, s: SourceState, alert: Optional[AlertEntry] = None):
        with open(self._log_path, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([
                _now(), s.name, s.usb_port, s.signal,
                s.video.fps, s.video.res, s.video.bitrate,
                s.video.frames, s.video.dropped,
                round(s.audio.level, 1), s.audio.clipping,
                s.uptime,
                alert.kind    if alert else "",
                alert.message if alert else "",
            ])

    # ── Public API ────────────────────────────────────────────────────────────
    def start(self):
        self._timer.start()

    def stop(self):
        self._timer.stop()

    def toggle_source(self, source_id: int):
        s = self.sources[source_id]
        s.active = not s.active
        if s.active:
            s.signal  = SIGNAL_GOOD
            s.uptime  = 0
            s.video   = VideoStats(res=s.video.res)
            s.audio   = AudioStats()
            s.alerts.clear()
        else:
            s.signal = SIGNAL_NONE
            s.video.fps     = 0
            s.video.bitrate = 0.0
            s.audio.level   = 0.0
        self.source_updated.emit(source_id)

    def toggle_group(self, group: int):
        group_srcs = [s for s in self.sources if s.group == group]
        any_active = any(s.active for s in group_srcs)
        for s in group_srcs:
            s.active = not any_active
            if s.active:
                s.signal = SIGNAL_GOOD
                s.uptime = 0
                s.alerts.clear()
            else:
                s.signal = SIGNAL_NONE
                s.video.fps = s.video.bitrate = 0
                s.audio.level = 0.0
            self.source_updated.emit(s.id)

    def get_global_alerts(self) -> List[AlertEntry]:
        return list(self._global_alerts)

    def clear_source_alerts(self, source_id: int):
        self.sources[source_id].alerts.clear()

    def export_report(self, path: str) -> str:
        """Xuất báo cáo JSON tóm tắt phiên."""
        report = {
            "generated_at": _now(),
            "log_file": self._log_path,
            "summary": {
                "total_sources": self.num_sources,
                "active_sources": sum(1 for s in self.sources if s.active),
                "lost_sources": sum(1 for s in self.sources if s.signal == SIGNAL_LOST),
                "total_frames": sum(s.video.frames for s in self.sources),
                "total_dropped": sum(s.video.dropped for s in self.sources),
                "total_alerts": len(self._global_alerts),
            },
            "sources": [],
        }
        for s in self.sources:
            report["sources"].append({
                "id": s.id, "name": s.name, "usb": s.usb_port,
                "group": GROUP_NAMES[s.group],
                "active": s.active, "signal": s.signal,
                "uptime_sec": s.uptime,
                "video": asdict(s.video),
                "audio": {
                    "level": round(s.audio.level, 1),
                    "sample_rate": s.audio.sample_rate,
                    "channels": s.audio.channels,
                    "clipping": s.audio.clipping,
                },
                "alerts_count": len(s.alerts),
            })
        report["alerts_log"] = [
            {"time": a.timestamp, "src": a.source, "kind": a.kind, "msg": a.message}
            for a in self._global_alerts[-200:]
        ]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        return path

    # ── Simulation tick ───────────────────────────────────────────────────────
    def _tick(self):
        for s in self.sources:
            if not s.active:
                continue
            changed = self._update_signal(s)
            self._update_video(s)
            self._update_audio(s)
            s.uptime += 1

            # Update histories
            s.bitrate_history = s.bitrate_history[1:] + [s.video.bitrate]
            s.audio_history   = s.audio_history[1:]   + [s.audio.level]

            # Log every 10 ticks (~5 s) or on alert
            if s.uptime % 10 == 0:
                self._write_log(s)

            if changed:
                self._write_log(s, changed)
                self.alert_fired.emit(s.name, changed.kind, changed.message)

            self.source_updated.emit(s.id)

        self.tick_done.emit()

    def _update_signal(self, s: SourceState) -> Optional[AlertEntry]:
        r = random.random()
        prev = s.signal
        if s.signal == SIGNAL_GOOD:
            if r < 0.006:   s.signal = SIGNAL_DEGRADED
            elif r < 0.002: s.signal = SIGNAL_LOST
        elif s.signal == SIGNAL_DEGRADED:
            if r < 0.06:    s.signal = SIGNAL_GOOD
            elif r < 0.018: s.signal = SIGNAL_LOST
        elif s.signal == SIGNAL_LOST:
            if r < 0.05:    s.signal = SIGNAL_DEGRADED

        if s.signal == prev:
            return None

        if s.signal == SIGNAL_LOST:
            kind, msg = "error", "Mất tín hiệu!"
        elif s.signal == SIGNAL_DEGRADED and prev == SIGNAL_GOOD:
            kind, msg = "warn",  "Tín hiệu suy yếu"
        elif s.signal == SIGNAL_GOOD:
            kind, msg = "info",  "Tín hiệu phục hồi"
        else:
            return None

        entry = AlertEntry(_now(), s.name, kind, msg)
        s.alerts.append(entry)
        if len(s.alerts) > 50:
            s.alerts = s.alerts[-50:]
        self._global_alerts.append(entry)
        if len(self._global_alerts) > 500:
            self._global_alerts = self._global_alerts[-500:]
        return entry

    def _update_video(self, s: SourceState):
        ok  = s.signal == SIGNAL_GOOD
        deg = s.signal == SIGNAL_DEGRADED
        s.video.fps     = 60 if ok else (random.randint(15, 45) if deg else 0)
        s.video.bitrate = (
            round(random.uniform(16, 24), 1) if ok else
            round(random.uniform(2, 10),  1) if deg else 0.0
        )
        if ok or deg:
            s.video.frames += 1
        if deg and random.random() < 0.25:
            s.video.dropped += 1

    def _update_audio(self, s: SourceState):
        ok  = s.signal == SIGNAL_GOOD
        deg = s.signal == SIGNAL_DEGRADED
        prev_clip = s.audio.clipping
        s.audio.level    = (
            random.uniform(35, 85) if ok else
            random.uniform(5,  30) if deg else 0.0
        )
        s.audio.clipping = s.audio.level > 88
        if s.audio.clipping and not prev_clip:
            entry = AlertEntry(_now(), s.name, "warn", "Audio clipping")
            s.alerts.append(entry)
            self._global_alerts.append(entry)
            self.alert_fired.emit(s.name, "warn", "Audio clipping")
