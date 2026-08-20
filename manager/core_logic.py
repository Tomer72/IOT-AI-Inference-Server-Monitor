"""Deterministic parsing, status classification, and relay decisions."""

import json

from common.config import (
    COOLING_OFF_TEMPERATURE,
    COOLING_ON_TEMPERATURE,
    THRESHOLDS,
)

REQUIRED_METRICS = tuple(THRESHOLDS)
SEVERITY = {"INFO": 0, "WARNING": 1, "ALARM": 2}


def parse_json_object(payload):
    """Decode an MQTT payload and require a JSON object."""
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8")
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError("payload must be a JSON object")
    return data


def validate_metrics(data):
    """Return a clean numeric metrics snapshot or raise ValueError."""
    missing = [name for name in REQUIRED_METRICS if name not in data]
    if missing:
        raise ValueError(f"missing metrics: {', '.join(missing)}")

    metrics = {}
    for name in REQUIRED_METRICS:
        value = data[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be numeric")
        metrics[name] = value

    if not 0 <= metrics["gpu_utilization"] <= 100:
        raise ValueError("gpu_utilization must be between 0 and 100")
    if not 0 <= metrics["vram_usage"] <= 100:
        raise ValueError("vram_usage must be between 0 and 100")
    if not 0 <= metrics["gpu_temperature"] <= 120:
        raise ValueError("gpu_temperature must be between 0 and 120")
    if metrics["inference_latency"] < 0:
        raise ValueError("inference_latency cannot be negative")
    return metrics


def classify_metric(metric_name, value):
    limits = THRESHOLDS[metric_name]
    if value >= limits["alarm"]:
        return "ALARM"
    if value >= limits["warning"]:
        return "WARNING"
    return "INFO"


def classify_snapshot(metrics):
    metric_statuses = {
        name: classify_metric(name, value) for name, value in metrics.items()
    }
    overall = max(metric_statuses.values(), key=SEVERITY.get)
    reasons = [
        name.upper() for name, status in metric_statuses.items() if status == overall
    ]
    return metric_statuses, overall, reasons


def next_cooling_state(gpu_temperature, current_state):
    """Apply 80°C ON / 72°C OFF hysteresis."""
    if gpu_temperature >= COOLING_ON_TEMPERATURE:
        return "ON"
    if gpu_temperature <= COOLING_OFF_TEMPERATURE:
        return "OFF"
    return current_state
