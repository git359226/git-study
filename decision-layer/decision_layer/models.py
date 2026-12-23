"""遥测消息的数据模型与解析。"""
from dataclasses import dataclass
from typing import Optional, Union


@dataclass
class PresenceReading:
    node_id: str
    presence: bool
    distance_cm: Optional[int] = None


@dataclass
class ContactReading:  # 门 / 窗
    node_id: str
    kind: str  # "door" | "window"
    open: bool


@dataclass
class TempHumidityReading:
    node_id: str
    temperature_c: float
    humidity_pct: float


@dataclass
class RfidEvent:
    node_id: str
    card_id: str
    action: str  # "enter" | "exit"


@dataclass
class StatusEvent:
    node_id: str
    online: bool


Telemetry = Union[PresenceReading, ContactReading, TempHumidityReading, RfidEvent, StatusEvent]


def _as_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "on", "yes")
    return bool(value)


def parse_telemetry(kind, node_id, payload):
    """把 MQTT 消息解析为类型化事件;无法识别返回 None。"""
    try:
        if kind == "presence":
            return PresenceReading(
                node_id=node_id,
                presence=_as_bool(payload.get("presence")),
                distance_cm=payload.get("distance_cm"))
        if kind == "door":
            return ContactReading(node_id=node_id, kind="door", open=_as_bool(payload.get("open")))
        if kind == "window":
            return ContactReading(node_id=node_id, kind="window", open=_as_bool(payload.get("open")))
        if kind == "temp_humidity":
            return TempHumidityReading(
                node_id=node_id,
                temperature_c=float(payload.get("temperature_c", 0)),
                humidity_pct=float(payload.get("humidity_pct", 0)))
        if kind == "rfid":
            return RfidEvent(
                node_id=node_id,
                card_id=str(payload.get("card_id", "")),
                action=str(payload.get("action", "")).lower())
        if kind == "status":
            return StatusEvent(node_id=node_id, online=_as_bool(payload.get("online")))
    except (TypeError, ValueError):
        return None
    return None
