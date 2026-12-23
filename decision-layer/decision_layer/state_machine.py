"""状态机:维护在场人数 / 有人状态,驱动规则引擎。"""
import logging
import threading
import time

from . import topics
from .models import (PresenceReading, ContactReading, TempHumidityReading,
                     RfidEvent, StatusEvent, parse_telemetry)

log = logging.getLogger("decision.state_machine")


class DecisionStateMachine:
    def __init__(self, config, storage, rules, gateway=None):
        self.config = config
        self.storage = storage
        self.rules = rules
        self.gateway = gateway

        self.occupancy = 0          # RFID 进出计数
        self.presence = False       # 存在传感器(去抖后)
        self.occupied = False       # 房间是否有人(派生)

        self.lights_on = False
        self.outlets_on = True      # 插座默认上电,离场自动断电

        self.window_states = {}     # node_id -> bool
        self.door_states = {}       # node_id -> bool
        self.temp_humidity = {}     # node_id -> (temperature_c, humidity_pct)

        self._nodes = set()         # 所有见过的节点
        self._presence_raw = {}     # node_id -> bool(存在传感器原始值)
        self._vacancy_timer = None
        self._occupancy_period_id = None
        self._light_usage_id = None

    def attach_gateway(self, gateway):
        self.gateway = gateway

    # ---------- 入口 ----------
    def handle_telemetry(self, node_id, kind, payload):
        if node_id == "system" and kind == "command":
            self.handle_command(payload)
            return
        ev = parse_telemetry(kind, node_id, payload)
        if ev is None:
            log.warning("无法解析遥测: %s/%s %r", node_id, kind, payload)
            return
        self._nodes.add(node_id)
        self.storage.log_event(kind, node_id, payload)
        self.storage.upsert_node_status(node_id, True)
        self._dispatch(ev)
        self.publish_state()

    def handle_command(self, payload):
        action = payload.get("action")
        if action == "set_light":
            on = bool(payload.get("on"))
            if on and not self.lights_on:
                self.turn_lights_on()
            elif not on and self.lights_on:
                self.turn_lights_off()
        elif action == "set_outlet":
            on = bool(payload.get("on"))
            if on != self.outlets_on:
                self.outlets_on = on
                self._publish_control("outlet", {"on": on})
        else:
            log.warning("未知命令: %r", payload)
        self.publish_state()

    def _dispatch(self, ev):
        if isinstance(ev, PresenceReading):
            self._on_presence(ev)
        elif isinstance(ev, ContactReading):
            (self._on_door if ev.kind == "door" else self._on_window)(ev)
        elif isinstance(ev, TempHumidityReading):
            self.temp_humidity[ev.node_id] = (ev.temperature_c, ev.humidity_pct)
        elif isinstance(ev, RfidEvent):
            self._on_rfid(ev)
        elif isinstance(ev, StatusEvent):
            if not ev.online:
                self.storage.upsert_node_status(ev.node_id, False)
                self.rules.on_node_offline(self, ev.node_id)

    # ---------- 存在传感器 ----------
    def _on_presence(self, ev):
        self._presence_raw[ev.node_id] = ev.presence
        if any(self._presence_raw.values()):
            self._cancel_vacancy_timer()
            if not self.presence:
                self.presence = True
            self._recompute_occupied()
        else:
            self._schedule_vacancy()

    def _schedule_vacancy(self):
        if self._vacancy_timer is None:
            t = threading.Timer(self.config.presence_debounce_seconds, self._on_vacancy_timeout)
            t.daemon = True
            t.start()
            self._vacancy_timer = t

    def _cancel_vacancy_timer(self):
        if self._vacancy_timer is not None:
            self._vacancy_timer.cancel()
            self._vacancy_timer = None

    def _on_vacancy_timeout(self):
        self._vacancy_timer = None
        if any(self._presence_raw.values()):
            return  # 去抖期间又有人出现
        if self.presence:
            self.presence = False
            if self.occupancy > 0:
                log.warning("存在传感器判空但 RFID 计数=%d,以传感器为准清零", self.occupancy)
                self.occupancy = 0
            self._recompute_occupied()

    # ---------- 门 / 窗 ----------
    def _on_door(self, ev):
        self.door_states[ev.node_id] = ev.open
        self.rules.on_door_change(self, ev.node_id, ev.open)

    def _on_window(self, ev):
        self.window_states[ev.node_id] = ev.open
        self.rules.on_window_change(self, ev.node_id, ev.open)

    # ---------- RFID ----------
    def _on_rfid(self, ev):
        if ev.action == "enter":
            self.occupancy += 1
            self._recompute_occupied()
        elif ev.action == "exit":
            self.occupancy = max(0, self.occupancy - 1)
            self._recompute_occupied()

    # ---------- 派生状态 ----------
    def _recompute_occupied(self):
        new_occupied = self.presence or self.occupancy > 0
        if new_occupied == self.occupied:
            return
        if new_occupied:
            self._on_occupied()
        else:
            self._on_vacated()
        self.occupied = new_occupied

    def _on_occupied(self):
        log.info("房间有人(RFID 计数=%d)", self.occupancy)
        self._occupancy_period_id = self.storage.start_occupancy(time.time())
        self.rules.on_room_occupied(self)

    def _on_vacated(self):
        log.info("最后一人离开,房间清空")
        if self._occupancy_period_id is not None:
            self.storage.end_occupancy(self._occupancy_period_id, time.time())
            self._occupancy_period_id = None
        self.rules.on_room_vacated(self)

    # ---------- 动作 ----------
    def turn_lights_on(self):
        self.lights_on = True
        self._light_usage_id = self.storage.start_device_usage("light", "all", time.time())
        self._publish_control("light", {"on": True})

    def turn_lights_off(self):
        self.lights_on = False
        if self._light_usage_id is not None:
            self.storage.end_device_usage(self._light_usage_id, time.time(), self.config.light_watts)
            self._light_usage_id = None
        self._publish_control("light", {"on": False})

    def power_off_outlets(self):
        if self.outlets_on:
            self.outlets_on = False
            self._publish_control("outlet", {"on": False})

    def _publish_control(self, device, payload):
        if self.gateway is None:
            return
        # 若配置里指定了该设备的节点,定向下发;否则广播给所有已知节点,由节点自行判断。
        targets = self.config.device_nodes.get(device) or sorted(self._nodes)
        for nid in targets:
            self.gateway.publish(topics.control(self.config.topic_root, nid, device), payload)

    # ---------- 提醒 / 告警 / 状态 ----------
    def remind(self, message):
        log.warning("提醒: %s", message)
        self.storage.log_alarm("reminder", message)
        if self.gateway is not None:
            self.gateway.publish(topics.system(self.config.topic_root, "reminder"),
                                 {"message": message, "ts": time.time()})

    def raise_alarm(self, alarm_type, message, node_id=None):
        log.error("告警[%s]: %s", alarm_type, message)
        self.storage.log_alarm(alarm_type, message, node_id)
        if self.gateway is not None:
            self.gateway.publish(topics.system(self.config.topic_root, "alarm"),
                                 {"alarm_type": alarm_type, "message": message,
                                  "node_id": node_id, "ts": time.time()})

    def check_stale_nodes(self):
        stale = self.storage.stale_nodes(self.config.node_offline_timeout_seconds)
        for nid in stale:
            self.storage.upsert_node_status(nid, False)
            self.rules.on_node_offline(self, nid)
        return stale

    def publish_state(self):
        if self.gateway is not None:
            self.gateway.publish(topics.system(self.config.topic_root, "state"), self.snapshot())

    def snapshot(self):
        return {
            "occupancy": self.occupancy,
            "presence": self.presence,
            "occupied": self.occupied,
            "lights_on": self.lights_on,
            "outlets_on": self.outlets_on,
            "windows": self.window_states,
            "doors": self.door_states,
            "temp_humidity": self.temp_humidity,
            "ts": time.time(),
        }
