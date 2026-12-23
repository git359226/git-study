"""状态机 / 规则引擎单元测试(无需 MQTT broker)。"""
import time
import unittest

from decision_layer.config import Config
from decision_layer.rules import RuleEngine
from decision_layer.state_machine import DecisionStateMachine
from decision_layer.storage import Storage


class FakeGateway:
    def __init__(self):
        self.published = []

    def publish(self, topic, payload, retain=False):
        self.published.append((topic, payload))


def make_sm(debounce=0.05):
    cfg = Config(db_path=":memory:", presence_debounce_seconds=debounce)
    storage = Storage(cfg.db_path)
    rules = RuleEngine(cfg)
    gw = FakeGateway()
    sm = DecisionStateMachine(cfg, storage, rules, gw)
    return sm, gw


def telemetry(sm, node, kind, payload):
    sm.handle_telemetry(node, kind, payload)


class TestOccupancy(unittest.TestCase):
    def test_enter_turns_light_on(self):
        sm, gw = make_sm()
        telemetry(sm, "rfid-1", "rfid", {"card_id": "A", "action": "enter"})
        self.assertTrue(sm.occupied)
        self.assertTrue(sm.lights_on)
        # 有控制指令下发
        self.assertTrue(any("/control/light" in t for t, _ in gw.published))

    def test_presence_true_occupies(self):
        sm, gw = make_sm()
        telemetry(sm, "presence-1", "presence", {"presence": True})
        self.assertTrue(sm.occupied)

    def test_presence_false_is_debounced(self):
        sm, gw = make_sm()
        telemetry(sm, "presence-1", "presence", {"presence": True})
        telemetry(sm, "presence-1", "presence", {"presence": False})
        self.assertTrue(sm.occupied)  # 去抖窗口内仍算有人
        time.sleep(0.3)
        self.assertFalse(sm.occupied)

    def test_last_person_leaves_turns_off(self):
        sm, gw = make_sm()
        telemetry(sm, "rfid-1", "rfid", {"card_id": "A", "action": "enter"})
        telemetry(sm, "presence-1", "presence", {"presence": True})
        telemetry(sm, "presence-1", "presence", {"presence": False})
        telemetry(sm, "rfid-1", "rfid", {"card_id": "A", "action": "exit"})
        time.sleep(0.3)
        self.assertFalse(sm.occupied)
        self.assertFalse(sm.lights_on)
        self.assertFalse(sm.outlets_on)

    def test_window_reminder_on_vacate(self):
        sm, gw = make_sm()
        telemetry(sm, "presence-1", "presence", {"presence": True})
        telemetry(sm, "window-1", "window", {"open": True})
        telemetry(sm, "presence-1", "presence", {"presence": False})
        time.sleep(0.3)
        self.assertTrue(any("reminder" in t for t, _ in gw.published))


class TestManualCommand(unittest.TestCase):
    def test_set_light_manual(self):
        sm, gw = make_sm()
        sm.handle_command({"action": "set_light", "on": True})
        self.assertTrue(sm.lights_on)
        sm.handle_command({"action": "set_light", "on": False})
        self.assertFalse(sm.lights_on)

    def test_set_outlet_manual(self):
        sm, gw = make_sm()
        sm.handle_command({"action": "set_outlet", "on": False})
        self.assertFalse(sm.outlets_on)
        sm.handle_command({"action": "set_outlet", "on": True})
        self.assertTrue(sm.outlets_on)


class TestStorage(unittest.TestCase):
    def test_occupancy_usage_and_energy(self):
        storage = Storage(":memory:")
        t0 = time.time()
        pid = storage.start_occupancy(t0)
        storage.end_occupancy(pid, t0 + 100)          # 在场 100 秒
        lid = storage.start_device_usage("light", "all", t0)
        storage.end_device_usage(lid, t0 + 100, 12.0)  # 12W * 100s
        self.assertAlmostEqual(storage.usage_rate(t0, t0 + 200), 0.5, places=2)
        self.assertAlmostEqual(storage.energy_total(t0, t0 + 200), 12.0 * 100 / 3600.0, places=4)


if __name__ == "__main__":
    unittest.main()
