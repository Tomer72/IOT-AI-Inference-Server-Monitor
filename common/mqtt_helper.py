"""Minimal shared Paho MQTT setup used by all processes."""

import json
import uuid

import paho.mqtt.client as mqtt # type: ignore

from common.config import BROKER_HOST, BROKER_PORT, KEEPALIVE_SECONDS


def create_client(role, subscriptions=(), on_message=None, on_connected=None):
    client_id = f"{role}-{uuid.uuid4().hex[:8]}"
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=client_id,
        protocol=mqtt.MQTTv311,
    )

    def handle_connect(connected_client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            print(f"[{role}] Connected to {BROKER_HOST}")
            for topic in subscriptions:
                connected_client.subscribe(topic)
            if on_connected:
                on_connected(connected_client)
        else:
            print(f"[{role}] Connection failed: {reason_code}")

    def handle_disconnect(client, userdata, flags, reason_code, properties):
        if reason_code != 0:
            print(f"[{role}] Disconnected; Paho will retry")

    client.on_connect = handle_connect
    client.on_disconnect = handle_disconnect
    client.on_message = on_message
    return client


def start_client(client):
    client.connect_async(BROKER_HOST, BROKER_PORT, KEEPALIVE_SECONDS)
    client.loop_start()


def run_client_forever(client):
    client.connect(BROKER_HOST, BROKER_PORT, KEEPALIVE_SECONDS)
    client.loop_forever()


def publish_json(client, topic, payload, retain=False):
    message = json.dumps(payload, separators=(",", ":"))
    return client.publish(topic, message, qos=0, retain=retain)
