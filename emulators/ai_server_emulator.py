"""Deterministic AI inference server metrics emulator."""

import sys
from datetime import datetime, timezone

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import (
    QApplication,
    QGridLayout,
    QGroupBox,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from common.config import DEMO_MODES, PUBLISH_INTERVAL_SECONDS, TOPIC_METRICS
from common.mqtt_helper import create_client, publish_json, start_client


class MetricsEmulator(QMainWindow):
    def __init__(self):
        super().__init__()
        self.mode = "NORMAL"
        self.client = create_client("metrics-emulator")
        start_client(self.client)
        self.setWindowTitle("AI Server Metrics Emulator")
        self.setMinimumWidth(430)
        self._build_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.publish_metrics)
        self.timer.start(PUBLISH_INTERVAL_SECONDS * 1000)
        QTimer.singleShot(700, self.publish_metrics)

    def _build_ui(self):
        root = QVBoxLayout()
        title = QLabel("AI Inference Node #1")
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        root.addWidget(title)

        buttons = QGridLayout()
        for column, mode in enumerate(DEMO_MODES):
            button = QPushButton(mode)
            button.clicked.connect(lambda checked, value=mode: self.set_mode(value))
            buttons.addWidget(button, 0, column)
        root.addLayout(buttons)

        box = QGroupBox("Published metrics")
        grid = QGridLayout(box)
        self.value_labels = {}
        labels = {
            "gpu_utilization": "GPU utilization",
            "gpu_temperature": "GPU temperature",
            "vram_usage": "VRAM usage",
            "inference_latency": "Inference latency",
        }
        for row, (key, label) in enumerate(labels.items()):
            grid.addWidget(QLabel(label), row, 0)
            self.value_labels[key] = QLabel()
            grid.addWidget(self.value_labels[key], row, 1)
        root.addWidget(box)
        self.state_label = QLabel()
        root.addWidget(self.state_label)

        widget = QWidget()
        widget.setLayout(root)
        self.setCentralWidget(widget)
        self._refresh_values()

    def set_mode(self, mode):
        self.mode = mode
        self._refresh_values()
        self.publish_metrics()

    def _refresh_values(self):
        values = DEMO_MODES[self.mode]
        units = {
            "gpu_utilization": "%",
            "gpu_temperature": " °C",
            "vram_usage": "%",
            "inference_latency": " ms",
        }
        for key, label in self.value_labels.items():
            label.setText(f"{values[key]}{units[key]}")
        self.state_label.setText(f"Selected mode: {self.mode}")

    def publish_metrics(self):
        payload = dict(DEMO_MODES[self.mode])
        payload["mode"] = self.mode
        payload["timestamp"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        publish_json(self.client, TOPIC_METRICS, payload)
        self.state_label.setText(f"Published deterministic {self.mode} metrics")

    def closeEvent(self, event):
        self.client.disconnect()
        self.client.loop_stop()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = MetricsEmulator()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
