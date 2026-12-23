"""MQTT 网关:连接 broker、订阅遥测、发布控制/状态,失败自动重连。"""
import json
import logging
import threading

import paho.mqtt.client as mqtt

from . import topics

log = logging.getLogger("decision.mqtt")


class MqttGateway:
    def __init__(self, config, on_telemetry):
        self.config = config
        self.on_telemetry = on_telemetry
        self._connected = threading.Event()
        self.client = mqtt.Client(client_id=config.mqtt_client_id)
        if config.mqtt_username:
            self.client.username_pw_set(config.mqtt_username, config.mqtt_password)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            log.info("已连接 MQTT broker %s:%s", self.config.mqtt_host, self.config.mqtt_port)
            self.client.subscribe(topics.subscribe_filter(self.config.topic_root))
            self._connected.set()
        else:
            log.error("MQTT 连接失败 rc=%s", rc)

    def _on_disconnect(self, client, userdata, rc):
        self._connected.clear()
        log.warning("MQTT 断开 rc=%s(将自动重连)", rc)

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            payload = {}
        node_id, kind = topics.parse_telemetry_topic(self.config.topic_root, msg.topic)
        if node_id is None:
            log.debug("忽略未知 topic: %s", msg.topic)
            return
        self.on_telemetry(node_id, kind, payload)

    def connect(self):
        self.client.connect(self.config.mqtt_host, self.config.mqtt_port, keepalive=60)

    def loop_start(self):
        self.client.loop_start()

    def publish(self, topic, payload, retain=False):
        self.client.publish(topic, json.dumps(payload, ensure_ascii=False), retain=retain)

    def stop(self):
        self.client.loop_stop()
        self.client.disconnect()
