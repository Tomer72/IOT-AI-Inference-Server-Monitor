"""Manual emergency-stop button emulator."""

import sys
from datetime import datetime, timezone

from PyQt5.QtWidgets import QApplication, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

from common.config import TOPIC_EMERGENCY
from common.mqtt_helper import create_client, publish_json, start_client


class EmergencyButtonEmulator(QMainWindow):
    def __init__(self):
        super().__init__()
        self.client = create_client("emergency-emulator")
        start_client(self.client)
        self.setWindowTitle("Emergency Button Emulator")
        self.setMinimumWidth(360)

        layout = QVBoxLayout()
        layout.addWidget(QLabel("Manual maintenance emergency input"))
        button = QPushButton("EMERGENCY STOP")
        button.setMinimumHeight(80)
        button.setStyleSheet("font-size: 20px; font-weight: bold; background: #c62828; color: white;")
        button.clicked.connect(self.send_emergency)
        layout.addWidget(button)
        reset_button = QPushButton("RESET EMERGENCY")
        reset_button.setMinimumHeight(45)
        reset_button.clicked.connect(self.reset_emergency)
        layout.addWidget(reset_button)
        self.status_label = QLabel("Ready")
        layout.addWidget(self.status_label)

        widget = QWidget()
        widget.setLayout(layout)
        self.setCentralWidget(widget)

    def send_emergency(self):
        payload = {
            "event": "EMERGENCY_STOP",
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        publish_json(self.client, TOPIC_EMERGENCY, payload)
        self.status_label.setText("EMERGENCY_STOP published")

    def reset_emergency(self):
        payload = {
            "event": "RESET_EMERGENCY",
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        publish_json(self.client, TOPIC_EMERGENCY, payload)
        self.status_label.setText("RESET_EMERGENCY published")

    def closeEvent(self, event):
        self.client.disconnect()
        self.client.loop_stop()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = EmergencyButtonEmulator()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
