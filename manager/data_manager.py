"""Central MQTT processor: classify, persist, publish alarms, control cooling."""

import logging

from common.config import (
    DATABASE_PATH,
    TOPIC_ALARM,
    TOPIC_COOLING_SET,
    TOPIC_COOLING_STATUS,
    TOPIC_EMERGENCY,
    TOPIC_METRICS,
    TOPIC_STATUS,
)
from manager.core_logic import (
    classify_snapshot,
    next_cooling_state,
    parse_json_object,
    validate_metrics,
)
from manager.database import initialize_database, save_event, save_reading, utc_timestamp

logging.basicConfig(level=logging.INFO, format="%(asctime)s Manager | %(message)s")
LOGGER = logging.getLogger(__name__)


class DataManagerProcessor:
    """Broker-independent processing so the important behavior is easy to test."""

    def __init__(self, db_path=DATABASE_PATH):
        self.db_path = db_path
        self.cooling_requested_state = "OFF"
        self.last_reported_relay_state = None
        self.last_metric_status = None
        self.emergency_active = False
        self.latest_metrics = None
        self.latest_metric_statuses = None
        self.latest_metric_status = "INFO"
        self.latest_metric_reasons = []
        initialize_database(db_path)

    def process_message(self, topic, payload):
        data = parse_json_object(payload)
        if topic == TOPIC_METRICS:
            return self._process_metrics(data)
        if topic == TOPIC_EMERGENCY:
            return self._process_emergency(data)
        if topic == TOPIC_COOLING_STATUS:
            return self._process_relay_status(data)
        return []

    def _process_metrics(self, data):
        metrics = validate_metrics(data)
        metric_statuses, metric_overall, metric_reasons = classify_snapshot(metrics)
        self.latest_metrics = metrics
        self.latest_metric_statuses = metric_statuses
        self.latest_metric_status = metric_overall
        self.latest_metric_reasons = metric_reasons

        overall = "ALARM" if self.emergency_active else metric_overall
        reasons = ["EMERGENCY_STOP"] if self.emergency_active else metric_reasons
        save_reading(metrics, overall, self.db_path)

        new_cooling = next_cooling_state(
            metrics["gpu_temperature"], self.cooling_requested_state
        )
        outputs = []
        if new_cooling != self.cooling_requested_state:
            self.cooling_requested_state = new_cooling
            message = f"Cooling relay command: {new_cooling}"
            save_event("COOLING_COMMAND", message, "INFO", self.db_path)
            outputs.append((TOPIC_COOLING_SET, {"state": new_cooling}, True))

        status_payload = {
            "message_type": "SERVER_STATUS",
            "timestamp": utc_timestamp(),
            "metrics": metrics,
            "metric_statuses": metric_statuses,
            "status": overall,
            "reasons": reasons,
            "emergency_active": self.emergency_active,
            "cooling_requested": self.cooling_requested_state,
        }
        outputs.append((TOPIC_STATUS, status_payload, True))

        if (
            not self.emergency_active
            and metric_overall in {"WARNING", "ALARM"}
            and metric_overall != self.last_metric_status
        ):
            message = f"{metric_overall}: {', '.join(metric_reasons)}"
            save_event("STATUS_CHANGE", message, metric_overall, self.db_path)
            outputs.append(
                (
                    TOPIC_ALARM,
                    {"status": metric_overall, "message": message},
                    False,
                )
            )
        self.last_metric_status = metric_overall
        return outputs

    def _process_emergency(self, data):
        event = data.get("event")
        if event == "EMERGENCY_STOP":
            return self._activate_emergency()
        if event == "RESET_EMERGENCY":
            return self._reset_emergency()
        raise ValueError("unsupported emergency event")

    def _activate_emergency(self):
        if self.emergency_active:
            return [(TOPIC_STATUS, self._current_status_payload("EMERGENCY"), True)]
        self.emergency_active = True
        status = self._current_status_payload("EMERGENCY")
        message = "Emergency STOP activated"
        save_event("EMERGENCY_STOP", message, "ALARM", self.db_path)
        return [
            (TOPIC_ALARM, {"status": "ALARM", "message": message}, False),
            (TOPIC_STATUS, status, True),
        ]

    def _reset_emergency(self):
        if not self.emergency_active:
            return [
                (
                    TOPIC_STATUS,
                    self._current_status_payload("EMERGENCY_RESET"),
                    True,
                )
            ]
        self.emergency_active = False
        status = self._current_status_payload("EMERGENCY_RESET")
        message = "Emergency state reset"
        save_event("RESET_EMERGENCY", message, status["status"], self.db_path)
        return [
            (
                TOPIC_ALARM,
                {"status": status["status"], "message": message},
                False,
            ),
            (TOPIC_STATUS, status, True),
        ]

    def _current_status_payload(self, message_type):
        status = "ALARM" if self.emergency_active else self.latest_metric_status
        reasons = (
            ["EMERGENCY_STOP"]
            if self.emergency_active
            else self.latest_metric_reasons
        )
        payload = {
            "message_type": message_type,
            "timestamp": utc_timestamp(),
            "status": status,
            "reasons": reasons,
            "emergency_active": self.emergency_active,
            "cooling_requested": self.cooling_requested_state,
        }
        if self.latest_metrics is not None:
            payload["metrics"] = self.latest_metrics
            payload["metric_statuses"] = self.latest_metric_statuses
        return payload

    def _process_relay_status(self, data):
        state = data.get("state")
        if state not in {"ON", "OFF"}:
            raise ValueError("relay state must be ON or OFF")
        previous = self.last_reported_relay_state
        self.last_reported_relay_state = state
        if previous is None:
            self.cooling_requested_state = state
        elif state != previous:
            message = f"Cooling relay changed: {previous} → {state}"
            save_event("COOLING_STATUS", message, "INFO", self.db_path)
        return []


def main():
    from common.mqtt_helper import create_client, publish_json, run_client_forever

    processor = DataManagerProcessor()

    def on_message(client, userdata, message):
        try:
            outputs = processor.process_message(message.topic, message.payload)
            for topic, payload, retain in outputs:
                publish_json(client, topic, payload, retain=retain)
            LOGGER.info("Processed message from %s", message.topic)
        except (ValueError, UnicodeDecodeError) as error:
            LOGGER.warning("Rejected message from %s: %s", message.topic, error)

    client = create_client(
        "data-manager",
        subscriptions=(TOPIC_METRICS, TOPIC_EMERGENCY, TOPIC_COOLING_STATUS),
        on_message=on_message,
    )
    LOGGER.info("Starting Data Manager")
    try:
        run_client_forever(client)
    except KeyboardInterrupt:
        LOGGER.info("Stopping Data Manager")
        client.disconnect()


if __name__ == "__main__":
    main()
