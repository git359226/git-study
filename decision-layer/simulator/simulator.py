"""决策层测试模拟器:发布模拟节点遥测,无需真实硬件即可联调。"""
import argparse
import json
import time

import paho.mqtt.client as mqtt


def publish(client, root, node, kind, payload):
    client.publish(f"{root}/{node}/{kind}", json.dumps(payload))


def scenario_enter_leave(client, root, pause):
    print("[模拟] 人员进入:RFID enter + 存在=有人")
    publish(client, root, "rfid-1", "rfid", {"card_id": "A1B2C3D4", "action": "enter"})
    publish(client, root, "presence-1", "presence", {"presence": True, "distance_cm": 80})
    time.sleep(pause)
    print("[模拟] 人员离开:存在=无人 + RFID exit")
    publish(client, root, "presence-1", "presence", {"presence": False})
    publish(client, root, "rfid-1", "rfid", {"card_id": "A1B2C3D4", "action": "exit"})
    time.sleep(pause)


def scenario_window_open(client, root, pause):
    print("[模拟] 进入 -> 开窗 -> 离开(应触发离场关窗提醒)")
    publish(client, root, "rfid-1", "rfid", {"card_id": "X", "action": "enter"})
    publish(client, root, "presence-1", "presence", {"presence": True})
    time.sleep(1)
    publish(client, root, "window-1", "window", {"open": True})
    time.sleep(pause)
    publish(client, root, "presence-1", "presence", {"presence": False})
    publish(client, root, "rfid-1", "rfid", {"card_id": "X", "action": "exit"})
    time.sleep(pause)


def scenario_night_alarm(client, root, pause):
    print("[模拟] 夜间开窗告警(需处于夜间窗口,可临时把 config 的 night_start 设为 00:00 测试)")
    publish(client, root, "window-1", "window", {"open": True})
    time.sleep(pause)


SCENARIOS = {
    "enter_leave": scenario_enter_leave,
    "window_open": scenario_window_open,
    "night_alarm": scenario_night_alarm,
}


def main():
    p = argparse.ArgumentParser(description="决策层 MQTT 模拟器")
    p.add_argument("--host", default="localhost")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--root", default="lab")
    p.add_argument("--scenario", default="enter_leave", choices=list(SCENARIOS) + ["all"])
    p.add_argument("--pause", type=float, default=3.0, help="场景内每一步间隔秒数")
    args = p.parse_args()

    client = mqtt.Client(client_id="simulator")
    client.connect(args.host, args.port)
    client.loop_start()
    time.sleep(0.5)

    if args.scenario == "all":
        for name in ("enter_leave", "window_open"):
            SCENARIOS[name](client, args.root, args.pause)
    else:
        SCENARIOS[args.scenario](client, args.root, args.pause)

    time.sleep(1)
    client.loop_stop()
    client.disconnect()
    print("[模拟] 完成")


if __name__ == "__main__":
    main()
