"""Display-only PyQt dashboard for Data Manager status and actuator feedback."""

import sys

from PyQt5.QtCore import QObject, Qt, pyqtSignal # type: ignore
from PyQt5.QtWidgets import ( # type: ignore
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from common.config import TOPIC_ALARM, TOPIC_COOLING_STATUS, TOPIC_STATUS
from common.mqtt_helper import create_client, start_client
from gui.styles import APP_STYLESHEET, set_style_property
from manager.core_logic import parse_json_object


class GuiSignals(QObject):
    message_received = pyqtSignal(str, object)


class MainDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(APP_STYLESHEET)
        self.signals = GuiSignals()
        self.signals.message_received.connect(self.handle_message)

        def on_message(client, userdata, message):
            try:
                data = parse_json_object(message.payload)
                self.signals.message_received.emit(message.topic, data)
            except (ValueError, UnicodeDecodeError):
                print(f"[main-gui] Ignored invalid message on {message.topic}")

        self.client = create_client(
            "main-gui",
            subscriptions=(TOPIC_STATUS, TOPIC_ALARM, TOPIC_COOLING_STATUS),
            on_message=on_message,
        )
        start_client(self.client)
        self.setWindowTitle("AI Inference Server Monitor")
        self.setMinimumSize(920, 620)
        self.resize(1080, 700)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout()
        root.setContentsMargins(22, 18, 22, 20)
        root.setSpacing(13)
        title = QLabel("AI Inference Server Monitor")
        title.setObjectName("pageTitle")
        root.addWidget(title)
        subtitle = QLabel("Node #1  •  Live MQTT telemetry  •  Data Manager classified")
        subtitle.setObjectName("pageSubtitle")
        root.addWidget(subtitle)

        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(13)
        metric_names = [
            ("gpu_utilization", "GPU UTILIZATION", "%"),
            ("gpu_temperature", "GPU TEMPERATURE", " °C"),
            ("vram_usage", "VRAM USAGE", "%"),
            ("inference_latency", "INFERENCE LATENCY", " ms"),
        ]
        self.metric_labels = {}
        self.metric_status_labels = {}
        self.metric_cards = {}
        self.metric_units = {}
        for key, text, unit in metric_names:
            card = QFrame()
            card.setObjectName("metricCard")
            card.setProperty("status", "INFO")
            layout = QVBoxLayout(card)
            layout.setContentsMargins(16, 13, 16, 13)
            layout.setSpacing(5)
            metric_title = QLabel(text)
            metric_title.setObjectName("metricTitle")
            value_label = QLabel("—")
            value_label.setObjectName("metricValue")
            status_label = QLabel("WAITING")
            status_label.setObjectName("statusBadge")
            status_label.setProperty("status", "NEUTRAL")
            status_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(metric_title)
            layout.addWidget(value_label)
            layout.addWidget(status_label, 0, Qt.AlignLeft)
            metrics_row.addWidget(card, 1)
            self.metric_labels[key] = value_label
            self.metric_status_labels[key] = status_label
            self.metric_cards[key] = card
            self.metric_units[key] = unit
        root.addLayout(metrics_row)

        states = QHBoxLayout()
        states.setSpacing(13)
        self.overall_card = QFrame()
        self.overall_card.setObjectName("statusCard")
        self.overall_card.setProperty("status", "INFO")
        overall_layout = QVBoxLayout(self.overall_card)
        overall_layout.setContentsMargins(18, 14, 18, 14)
        overall_title = QLabel("SYSTEM STATUS")
        overall_title.setObjectName("metricTitle")
        self.overall_label = QLabel("INFO")
        self.overall_label.setObjectName("overallValue")
        self.overall_label.setProperty("status", "INFO")
        overall_layout.addWidget(overall_title)
        overall_layout.addWidget(self.overall_label)
        states.addWidget(self.overall_card, 1)

        safety_card = QFrame()
        safety_card.setObjectName("card")
        safety_layout = QVBoxLayout(safety_card)
        safety_layout.setContentsMargins(18, 14, 18, 14)
        safety_title = QLabel("COOLING / EMERGENCY")
        safety_title.setObjectName("sectionTitle")
        safety_layout.addWidget(safety_title)
        safety_values = QHBoxLayout()
        cooling_column = QVBoxLayout()
        cooling_caption = QLabel("Cooling Relay")
        cooling_caption.setObjectName("mutedText")
        self.cooling_label = QLabel("UNKNOWN")
        self.cooling_label.setObjectName("statusBadge")
        self.cooling_label.setProperty("status", "NEUTRAL")
        self.cooling_label.setAlignment(Qt.AlignCenter)
        cooling_column.addWidget(cooling_caption)
        cooling_column.addWidget(self.cooling_label, 0, Qt.AlignLeft)
        emergency_column = QVBoxLayout()
        emergency_caption = QLabel("Emergency")
        emergency_caption.setObjectName("mutedText")
        self.emergency_label = QLabel("CLEAR")
        self.emergency_label.setObjectName("statusBadge")
        self.emergency_label.setProperty("status", "INFO")
        self.emergency_label.setAlignment(Qt.AlignCenter)
        emergency_column.addWidget(emergency_caption)
        emergency_column.addWidget(self.emergency_label, 0, Qt.AlignLeft)
        safety_values.addLayout(cooling_column)
        safety_values.addLayout(emergency_column)
        safety_values.addStretch()
        safety_layout.addLayout(safety_values)
        states.addWidget(safety_card, 1)
        root.addLayout(states)

        events_card = QFrame()
        events_card.setObjectName("card")
        events_layout = QVBoxLayout(events_card)
        events_layout.setContentsMargins(16, 12, 16, 14)
        events_title = QLabel("RECENT EVENTS / ALERTS")
        events_title.setObjectName("sectionTitle")
        events_layout.addWidget(events_title)
        self.events = QTextEdit()
        self.events.setReadOnly(True)
        self.events.setPlaceholderText("Warning, alarm, and emergency events appear here")
        events_layout.addWidget(self.events)
        root.addWidget(events_card, 1)

        widget = QWidget()
        widget.setLayout(root)
        self.setCentralWidget(widget)

    def handle_message(self, topic, data):
        if topic == TOPIC_STATUS:
            self._display_status(data)
        elif topic == TOPIC_ALARM:
            self._append_event(data.get("status", "INFO"), data.get("message", "Event"))
        elif topic == TOPIC_COOLING_STATUS:
            state = data.get("state", "UNKNOWN")
            self.cooling_label.setText(state)
            set_style_property(
                self.cooling_label,
                "status",
                "WARNING" if state == "ON" else "NEUTRAL",
            )

    def _display_status(self, data):
        status = data.get("status", "INFO")
        self.overall_label.setText(status)
        set_style_property(self.overall_label, "status", status)
        set_style_property(self.overall_card, "status", status)
        emergency_active = data.get("emergency_active", False)
        emergency_text = "ACTIVE" if emergency_active else "CLEAR"
        self.emergency_label.setText(emergency_text)
        set_style_property(
            self.emergency_label, "status", "ALARM" if emergency_active else "INFO"
        )

        metrics = data.get("metrics", {})
        metric_statuses = data.get("metric_statuses", {})
        for key, label in self.metric_labels.items():
            if key in metrics:
                metric_status = metric_statuses.get(key, "INFO")
                label.setText(f"{metrics[key]}{self.metric_units[key]}")
                badge = self.metric_status_labels[key]
                badge.setText(metric_status)
                set_style_property(badge, "status", metric_status)
                set_style_property(self.metric_cards[key], "status", metric_status)

    def _append_event(self, status, message):
        self.events.append(message)

    def closeEvent(self, event):
        self.client.disconnect()
        self.client.loop_stop()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = MainDashboard()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
