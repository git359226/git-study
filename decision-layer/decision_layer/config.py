"""配置加载:内置默认值 + 可选 JSON 文件覆盖。"""
import json
import os
from dataclasses import dataclass, field

DEFAULTS = {
    "mqtt_host": "localhost",
    "mqtt_port": 1883,
    "mqtt_username": "",
    "mqtt_password": "",
    "mqtt_client_id": "decision-layer",
    "topic_root": "lab",
    "db_path": "lab.db",
    "presence_debounce_seconds": 5.0,
    "night_start": "22:00",
    "night_end": "06:00",
    "light_watts": 12.0,
    "outlet_watts": 100.0,
    "system_state_interval_seconds": 10.0,
    "node_offline_timeout_seconds": 60.0,
    "device_nodes": {"light": [], "outlet": []},
    "log_level": "INFO",
}


@dataclass
class Config:
    mqtt_host: str = DEFAULTS["mqtt_host"]
    mqtt_port: int = DEFAULTS["mqtt_port"]
    mqtt_username: str = DEFAULTS["mqtt_username"]
    mqtt_password: str = DEFAULTS["mqtt_password"]
    mqtt_client_id: str = DEFAULTS["mqtt_client_id"]
    topic_root: str = DEFAULTS["topic_root"]
    db_path: str = DEFAULTS["db_path"]
    presence_debounce_seconds: float = DEFAULTS["presence_debounce_seconds"]
    night_start: str = DEFAULTS["night_start"]
    night_end: str = DEFAULTS["night_end"]
    light_watts: float = DEFAULTS["light_watts"]
    outlet_watts: float = DEFAULTS["outlet_watts"]
    system_state_interval_seconds: float = DEFAULTS["system_state_interval_seconds"]
    node_offline_timeout_seconds: float = DEFAULTS["node_offline_timeout_seconds"]
    device_nodes: dict = field(default_factory=lambda: {"light": [], "outlet": []})
    log_level: str = DEFAULTS["log_level"]

    @classmethod
    def from_file(cls, path):
        """读取 JSON 配置,覆盖默认值;文件不存在则全用默认值。"""
        data = dict(DEFAULTS)
        if path:
            p = os.path.expanduser(path)
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    data.update(json.load(f))
        return cls(**data)


def parse_hhmm(value):
    """'22:00' -> (22, 0)"""
    h, m = str(value).split(":")
    return int(h), int(m)
