"""One-window presentation interface that preserves the MQTT architecture."""

import sqlite3
import sys

from PyQt5.QtCore import QObject, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFrame,
    QGridLayout,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from common.config import (
    DATABASE_PATH,
    DEMO_MODES,
    PUBLISH_INTERVAL_SECONDS,
    TOPIC_ALARM,
    TOPIC_COOLING_SET,
    TOPIC_COOLING_STATUS,
    TOPIC_EMERGENCY,
    TOPIC_METRICS,
    TOPIC_STATUS,
)
from common.mqtt_helper import create_client, publish_json, start_client
from gui.styles import APP_STYLESHEET, set_style_property
from manager.core_logic import parse_json_object
from manager.data_manager import DataManagerProcessor

STATUS_COLORS = {"INFO": "#2fbf71", "WARNING": "#f5a623", "ALARM": "#ef4444"}


class DemoSignals(QObject):
    status_received = pyqtSignal(object)
    alarm_received = pyqtSignal(object)
    relay_received = pyqtSignal(str)
    connection_changed = pyqtSignal(str, str)
    log_received = pyqtSignal(str)


class UnifiedDemo(QMainWindow):
    def __init__(self):
        super().__init__()
        self.mode = "NORMAL"
        self.metrics_active = True
        self.relay_state = "OFF"
        self.displayed_relay_state = None
        self.processor = DataManagerProcessor()
        self.setStyleSheet(APP_STYLESHEET)
        self.signals = DemoSignals()
        self._connect_signals()
        self._build_ui()
        self._create_mqtt_roles()

        self.publish_timer = QTimer(self)
        self.publish_timer.timeout.connect(self.publish_metrics)
        self.publish_timer.start(PUBLISH_INTERVAL_SECONDS * 1000)
        QTimer.singleShot(1200, self.publish_metrics)
        QTimer.singleShot(1500, self.refresh_database)

    def _connect_signals(self):
        self.signals.status_received.connect(self.display_status)
        self.signals.alarm_received.connect(self.display_alarm)
        self.signals.relay_received.connect(self.display_relay)
        self.signals.connection_changed.connect(self.display_connection)
        self.signals.log_received.connect(self.add_log)

    def _create_mqtt_roles(self):
        def manager_message(client, userdata, message):
            try:
                outputs = self.processor.process_message(message.topic, message.payload)
                for topic, payload, retain in outputs:
                    publish_json(client, topic, payload, retain=retain)
            except (ValueError, UnicodeDecodeError) as error:
                self.signals.log_received.emit(f"Manager rejected message: {error}")

        self.manager_client = create_client(
            "unified-manager",
            subscriptions=(TOPIC_METRICS, TOPIC_EMERGENCY, TOPIC_COOLING_STATUS),
            on_message=manager_message,
            on_connected=lambda client: self.signals.connection_changed.emit(
                "Manager", "Connected"
            ),
        )

        def relay_message(client, userdata, message):
            try:
                state = parse_json_object(message.payload).get("state")
                if state in {"ON", "OFF"}:
                    if state != self.relay_state:
                        self.relay_state = state
                        publish_json(
                            client,
                            TOPIC_COOLING_STATUS,
                            {"state": state},
                            retain=True,
                        )
            except (ValueError, UnicodeDecodeError):
                self.signals.log_received.emit("Relay ignored an invalid command")

        self.relay_client = create_client(
            "unified-relay",
            subscriptions=(TOPIC_COOLING_SET,),
            on_message=relay_message,
            on_connected=self._relay_connected,
        )

        def display_message(client, userdata, message):
            try:
                data = parse_json_object(message.payload)
                if message.topic == TOPIC_STATUS:
                    self.signals.status_received.emit(data)
                elif message.topic == TOPIC_ALARM:
                    self.signals.alarm_received.emit(data)
                elif message.topic == TOPIC_COOLING_STATUS:
                    self.signals.relay_received.emit(data.get("state", "UNKNOWN"))
            except (ValueError, UnicodeDecodeError):
                self.signals.log_received.emit("Display ignored an invalid message")

        self.display_client = create_client(
            "unified-display",
            subscriptions=(TOPIC_STATUS, TOPIC_ALARM, TOPIC_COOLING_STATUS),
            on_message=display_message,
            on_connected=lambda client: self.signals.connection_changed.emit(
                "Display", "Connected"
            ),
        )

        for client in (self.manager_client, self.relay_client, self.display_client):
            start_client(client)

    def _relay_connected(self, client):
        self.signals.connection_changed.emit("Relay", "Connected")
        publish_json(client, TOPIC_COOLING_STATUS, {"state": self.relay_state}, retain=True)

    def _build_ui(self):
        self.setWindowTitle("AI Inference Server Monitor — Unified Demo")
        self.setMinimumSize(1040, 720)
        self.resize(1180, 820)
        root = QVBoxLayout()
        root.setContentsMargins(22, 18, 22, 20)
        root.setSpacing(13)
        title = QLabel("AI Inference Server Monitor")
        title.setObjectName("pageTitle")
        root.addWidget(title)
        subtitle = QLabel("Live IoT Infrastructure Dashboard  •  Data Manager authoritative")
        subtitle.setObjectName("pageSubtitle")
        root.addWidget(subtitle)

        connection_row = QHBoxLayout()
        connection_row.setSpacing(8)
        self.connection_labels = {}
        for role in ("Manager", "Relay", "Display"):
            label = QLabel(f"○  {role}   Connecting")
            label.setObjectName("connectionChip")
            label.setProperty("state", "connecting")
            connection_row.addWidget(label)
            self.connection_labels[role] = label
        connection_row.addStretch()
        root.addLayout(connection_row)

        root.addLayout(self._build_metrics_row())

        status_row = QHBoxLayout()
        status_row.setSpacing(13)
        status_row.addWidget(self._build_overall_card(), 1)
        status_row.addWidget(self._build_safety_card(), 1)
        root.addLayout(status_row)

        root.addWidget(self._build_controls())
        root.addWidget(self._build_events())
        root.addWidget(self._build_database(), 1)
        widget = QWidget()
        widget.setLayout(root)
        self.setCentralWidget(widget)

    def _build_metrics_row(self):
        row = QHBoxLayout()
        row.setSpacing(13)
        self.metric_labels = {}
        self.metric_status_labels = {}
        self.metric_cards = {}
        self.metric_units = {}
        metrics = {
            "gpu_utilization": ("GPU UTILIZATION", "%"),
            "gpu_temperature": ("GPU TEMPERATURE", " °C"),
            "vram_usage": ("VRAM USAGE", "%"),
            "inference_latency": ("INFERENCE LATENCY", " ms"),
        }
        for key, (title, unit) in metrics.items():
            card = QFrame()
            card.setObjectName("metricCard")
            card.setProperty("status", "INFO")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(16, 13, 16, 13)
            card_layout.setSpacing(5)
            title_label = QLabel(title)
            title_label.setObjectName("metricTitle")
            value_label = QLabel("—")
            value_label.setObjectName("metricValue")
            status_label = QLabel("WAITING")
            status_label.setObjectName("statusBadge")
            status_label.setProperty("status", "NEUTRAL")
            status_label.setAlignment(Qt.AlignCenter)
            card_layout.addWidget(title_label)
            card_layout.addWidget(value_label)
            card_layout.addWidget(status_label, 0, Qt.AlignLeft)
            row.addWidget(card, 1)
            self.metric_labels[key] = value_label
            self.metric_status_labels[key] = status_label
            self.metric_cards[key] = card
            self.metric_units[key] = unit
        return row

    def _build_controls(self):
        box = QFrame()
        box.setObjectName("card")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(16, 13, 16, 14)
        layout.setSpacing(9)
        heading = QLabel("DEMO CONTROLS")
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        buttons = QHBoxLayout()
        buttons.setSpacing(9)
        self.mode_buttons = {}
        for mode in DEMO_MODES:
            button = QPushButton(mode)
            button.setObjectName("modeButton")
            button.setProperty("mode", mode)
            button.setMinimumHeight(42)
            button.clicked.connect(lambda checked, value=mode: self.select_mode(value))
            buttons.addWidget(button)
            self.mode_buttons[mode] = button
        self.selected_mode = QLabel("Publishing: NORMAL")
        self.selected_mode.setObjectName("mutedText")
        buttons.addWidget(self.selected_mode)
        buttons.addStretch()
        layout.addLayout(buttons)

        safety_buttons = QHBoxLayout()
        safety_buttons.setSpacing(9)
        emergency = QPushButton("EMERGENCY STOP")
        emergency.setObjectName("emergencyStopButton")
        emergency.setMinimumHeight(48)
        emergency.clicked.connect(self.publish_emergency)
        safety_buttons.addWidget(emergency, 2)
        reset = QPushButton("RESET EMERGENCY")
        reset.setObjectName("resetButton")
        reset.setMinimumHeight(48)
        reset.clicked.connect(self.reset_emergency)
        safety_buttons.addWidget(reset, 1)
        layout.addLayout(safety_buttons)
        self._highlight_mode()
        return box

    def _build_overall_card(self):
        box = QFrame()
        box.setObjectName("statusCard")
        box.setProperty("status", "INFO")
        self.overall_card = box
        layout = QVBoxLayout(box)
        layout.setContentsMargins(18, 14, 18, 14)
        title = QLabel("SYSTEM STATUS")
        title.setObjectName("metricTitle")
        self.overall_label = QLabel("INFO")
        self.overall_label.setObjectName("overallValue")
        self.overall_label.setProperty("status", "INFO")
        layout.addWidget(title)
        layout.addWidget(self.overall_label)
        detail = QLabel("Processed from the latest Data Manager status")
        detail.setObjectName("mutedText")
        layout.addWidget(detail)
        return box

    def _build_safety_card(self):
        box = QFrame()
        box.setObjectName("card")
        layout = QGridLayout(box)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setHorizontalSpacing(20)
        heading = QLabel("COOLING / EMERGENCY")
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading, 0, 0, 1, 2)
        cooling_title = QLabel("Cooling Relay")
        cooling_title.setObjectName("mutedText")
        layout.addWidget(cooling_title, 1, 0)
        self.cooling_label = QLabel("OFF")
        self.cooling_label.setObjectName("statusBadge")
        self.cooling_label.setProperty("status", "NEUTRAL")
        self.cooling_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.cooling_label, 2, 0, 1, 1, Qt.AlignLeft)
        emergency_title = QLabel("Emergency")
        emergency_title.setObjectName("mutedText")
        layout.addWidget(emergency_title, 1, 1)
        self.emergency_label = QLabel("CLEAR")
        self.emergency_label.setObjectName("statusBadge")
        self.emergency_label.setProperty("status", "INFO")
        self.emergency_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.emergency_label, 2, 1, 1, 1, Qt.AlignLeft)
        return box

    def _build_events(self):
        box = QFrame()
        box.setObjectName("card")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(16, 12, 16, 13)
        heading = QLabel("RECENT EVENTS")
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        self.event_log = QTextEdit()
        self.event_log.setReadOnly(True)
        self.event_log.setMaximumHeight(90)
        layout.addWidget(self.event_log)
        return box

    def _build_database(self):
        box = QFrame()
        box.setObjectName("card")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(16, 12, 16, 14)
        top = QHBoxLayout()
        heading = QLabel("SQLITE EVENTS")
        heading.setObjectName("sectionTitle")
        top.addWidget(heading)
        top.addStretch()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh_database)
        top.addWidget(refresh)
        layout.addLayout(top)
        self.db_table = QTableWidget(0, 4)
        self.db_table.setHorizontalHeaderLabels(
            ["Time", "Type", "Status", "Message"]
        )
        header = self.db_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        self.db_table.verticalHeader().setVisible(False)
        self.db_table.setAlternatingRowColors(True)
        self.db_table.setShowGrid(False)
        self.db_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.db_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.db_table.verticalHeader().setDefaultSectionSize(34)
        layout.addWidget(self.db_table)
        return box

    def select_mode(self, mode):
        self.mode = mode
        self.metrics_active = True
        if not self.publish_timer.isActive():
            self.publish_timer.start(PUBLISH_INTERVAL_SECONDS * 1000)
        self.selected_mode.setText(f"Publishing: {mode}")
        self._highlight_mode()
        self.publish_metrics()
        self.add_log(f"Metrics mode selected: {mode}")

    def _highlight_mode(self):
        for mode, button in self.mode_buttons.items():
            set_style_property(button, "selected", mode == self.mode)

    def publish_metrics(self):
        if not self.metrics_active:
            return
        payload = dict(DEMO_MODES[self.mode], mode=self.mode)
        publish_json(self.display_client, TOPIC_METRICS, payload)

    def publish_emergency(self):
        publish_json(
            self.display_client, TOPIC_EMERGENCY, {"event": "EMERGENCY_STOP"}
        )

    def reset_emergency(self):
        publish_json(
            self.display_client, TOPIC_EMERGENCY, {"event": "RESET_EMERGENCY"}
        )

    def display_status(self, data):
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

    def display_alarm(self, data):
        self.add_log(data.get("message", "Event"))
        QTimer.singleShot(200, self.refresh_database)

    def display_relay(self, state):
        if state not in {"ON", "OFF"}:
            return
        previous = self.displayed_relay_state
        if state == previous:
            return
        self.displayed_relay_state = state
        self.cooling_label.setText(state)
        set_style_property(
            self.cooling_label, "status", "WARNING" if state == "ON" else "NEUTRAL"
        )
        if previous is not None:
            self.add_log(f"Cooling relay changed: {previous} → {state}")
        QTimer.singleShot(200, self.refresh_database)

    def display_connection(self, role, state):
        label = self.connection_labels[role]
        connected = state.lower() == "connected"
        label.setText(f"{'●' if connected else '○'}  {role}   {state}")
        set_style_property(label, "state", "connected" if connected else "connecting")

    def add_log(self, message):
        print(f"[unified-demo] {message}")
        self.event_log.append(message)

    def refresh_database(self):
        with sqlite3.connect(DATABASE_PATH) as connection:
            rows = connection.execute(
                """SELECT timestamp, event_type, status, message
                   FROM events ORDER BY id DESC LIMIT 10"""
            ).fetchall()
        self.db_table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            display_row = (row[0].replace("T", " ")[:19], *row[1:])
            for column, value in enumerate(display_row):
                item = QTableWidgetItem(str(value))
                if column == 2:
                    item.setForeground(QColor(STATUS_COLORS.get(str(value), "#9aa4b2")))
                    item.setTextAlignment(Qt.AlignCenter)
                self.db_table.setItem(row_index, column, item)

    def closeEvent(self, event):
        for client in (self.display_client, self.relay_client, self.manager_client):
            client.disconnect()
            client.loop_stop()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = UnifiedDemo()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
