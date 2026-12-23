"""决策层 / 后端 主入口。"""
import argparse
import logging
import signal
import sys
import threading
import time

from .config import Config
from .mqtt_client import MqttGateway
from .rules import RuleEngine
from .state_machine import DecisionStateMachine
from .storage import Storage


def build_parser():
    p = argparse.ArgumentParser(description="智慧实验室 · 决策层/后端")
    p.add_argument("-c", "--config", default="config.json", help="配置文件路径(JSON)")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    config = Config.from_file(args.config)
    logging.basicConfig(
        level=getattr(logging, config.log_level.upper(), logging.INFO),
        format="%(asctime)s %(name)s %(levelname)s %(message)s")
    log = logging.getLogger("decision")

    storage = Storage(config.db_path)
    rules = RuleEngine(config)
    sm = DecisionStateMachine(config, storage, rules)
    gw = MqttGateway(config, on_telemetry=sm.handle_telemetry)
    sm.attach_gateway(gw)

    gw.connect()
    gw.loop_start()

    stop = threading.Event()
    last_state_publish = 0.0

    def watchdog():
        nonlocal last_state_publish
        while not stop.is_set():
            stop.wait(min(config.node_offline_timeout_seconds / 2.0,
                          config.system_state_interval_seconds or 1.0))
            sm.check_stale_nodes()
            now = time.time()
            if (config.system_state_interval_seconds > 0
                    and now - last_state_publish >= config.system_state_interval_seconds):
                sm.publish_state()
                last_state_publish = now

    threading.Thread(target=watchdog, daemon=True).start()
    log.info("决策层已启动: 订阅 %s, 数据库 %s", config.topic_root, config.db_path)

    def shutdown(signum, frame):
        log.info("正在退出决策层...")
        stop.set()
        gw.stop()
        storage.close()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        shutdown(None, None)


if __name__ == "__main__":
    main()
