"""Shared broker, topic, threshold, and demo configuration."""

from pathlib import Path

BROKER_HOST = "broker.hivemq.com"
BROKER_PORT = 1883
KEEPALIVE_SECONDS = 60

TOPIC_PREFIX = "iot/hit/ai-server-monitor-01"
TOPIC_METRICS = f"{TOPIC_PREFIX}/metrics"
TOPIC_EMERGENCY = f"{TOPIC_PREFIX}/emergency"
TOPIC_COOLING_SET = f"{TOPIC_PREFIX}/cooling/set"
TOPIC_COOLING_STATUS = f"{TOPIC_PREFIX}/cooling/status"
TOPIC_STATUS = f"{TOPIC_PREFIX}/status"
TOPIC_ALARM = f"{TOPIC_PREFIX}/alarm"

THRESHOLDS = {
    "gpu_utilization": {"warning": 80, "alarm": 95},
    "gpu_temperature": {"warning": 70, "alarm": 80},
    "vram_usage": {"warning": 80, "alarm": 90},
    "inference_latency": {"warning": 500, "alarm": 1000},
}

COOLING_ON_TEMPERATURE = 80
COOLING_OFF_TEMPERATURE = 72
PUBLISH_INTERVAL_SECONDS = 3

DEMO_MODES = {
    "NORMAL": {
        "gpu_utilization": 45,
        "gpu_temperature": 62,
        "vram_usage": 55,
        "inference_latency": 180,
    },
    "WARNING": {
        "gpu_utilization": 85,
        "gpu_temperature": 76,
        "vram_usage": 84,
        "inference_latency": 650,
    },
    "CRITICAL": {
        "gpu_utilization": 99,
        "gpu_temperature": 88,
        "vram_usage": 96,
        "inference_latency": 1400,
    },
}

DATABASE_PATH = Path(__file__).resolve().parent.parent / "data" / "monitoring.db"
