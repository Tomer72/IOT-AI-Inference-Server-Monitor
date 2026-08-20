"""Cooling relay actuator emulator controlled only by Data Manager commands."""

import sys

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget

from common.config import TOPIC_COOLING_SET, TOPIC_COOLING_STATUS
from common.mqtt_helper import create_client, publish_json, start_client
from manager.core_logic import parse_json_object


class RelaySignals(QObject):
    state_received = pyqtSignal(str)


class CoolingRelayEmulator(QMainWindow):
    def __init__(self):
        super().__init__()
        self.state = "OFF"
        self.signals = RelaySignals()
        self.signals.state_received.connect(self.apply_state)

        def on_message(client, userdata, message):
            try:
                state = parse_json_object(message.payload).get("state")
                if state in {"ON", "OFF"}:
                    self.signals.state_received.emit(state)
            except (ValueError, UnicodeDecodeError):
                print("[cooling-relay] Ignored invalid command")

        self.client = create_client(
            "cooling-relay",
            subscriptions=(TOPIC_COOLING_SET,),
            on_message=on_message,
            on_connected=lambda client: self.publish_state(),
        )
        start_client(self.client)
        self.setWindowTitle("Cooling Relay Emulator")
        self.setMinimumWidth(340)

        layout = QVBoxLayout()
        layout.addWidget(QLabel("Simulated GPU cooling/fan relay"))
        self.state_label = QLabel()
        self.state_label.setStyleSheet("font-size: 36px; font-weight: bold;")
        layout.addWidget(self.state_label)
        self.detail_label = QLabel("Waiting for Data Manager command")
        layout.addWidget(self.detail_label)
        widget = QWidget()
        widget.setLayout(layout)
        self.setCentralWidget(widget)
        self._refresh()

    def apply_state(self, state):
        changed = state != self.state
        if not changed:
            self.detail_label.setText(f"Relay already {state}")
            return
        previous = self.state
        self.state = state
        self._refresh()
        self.detail_label.setText(f"State changed: {previous} → {state}")
        print(f"Cooling Relay: {previous} → {state}")
        self.publish_state()

    def _refresh(self):
        color = "#c62828" if self.state == "ON" else "#455a64"
        self.state_label.setText(f"Cooling Relay: {self.state}")
        self.state_label.setStyleSheet(
            f"font-size: 36px; font-weight: bold; color: {color};"
        )

    def publish_state(self):
        publish_json(
            self.client, TOPIC_COOLING_STATUS, {"state": self.state}, retain=True
        )

    def closeEvent(self, event):
        self.client.disconnect()
        self.client.loop_stop()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = CoolingRelayEmulator()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
