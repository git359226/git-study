"""MQTT Topic 约定(与 ①架构岗 对齐的接口契约,最终以架构文档为准)。

节点 -> 中枢(遥测/上报,决策层订阅):
    {root}/{node_id}/presence        {"presence": true|false, "distance_cm": 150}
    {root}/{node_id}/door            {"open": true|false}
    {root}/{node_id}/window          {"open": true|false}
    {root}/{node_id}/temp_humidity   {"temperature_c": 25.5, "humidity_pct": 60}
    {root}/{node_id}/rfid            {"card_id": "A1B2C3D4", "action": "enter"|"exit"}
    {root}/{node_id}/status          {"online": true|false}   (节点 LWT 遗嘱消息上报离线)

中枢 -> 节点(控制,决策层发布,控制层订阅):
    {root}/{node_id}/control/light    {"on": true|false}
    {root}/{node_id}/control/outlet   {"on": true|false}

中枢 -> 服务层(状态/提醒/告警,决策层发布,Flask 面板订阅):
    {root}/system/state               {"occupancy": 3, "lights_on": true, ...}
    {root}/system/reminder            {"message": "...", "ts": ...}
    {root}/system/alarm               {"alarm_type": "...", "message": "...", ...}

服务层 -> 中枢(手动控制,决策层订阅):
    {root}/system/command             {"action": "set_light"|"set_outlet", "on": true|false}
"""


def _join(root, *parts):
    return "/".join([root, *parts])


def telemetry(root, node_id, kind):
    return _join(root, node_id, kind)


def control(root, node_id, kind):
    return _join(root, node_id, "control", kind)


def system(root, kind):
    return _join(root, "system", kind)


def subscribe_filter(root):
    """订阅所有节点的遥测与系统命令(均为 root 下两层)。"""
    return f"{root}/+/+"


def parse_telemetry_topic(root, topic):
    """解析 topic,返回 (node_id, kind);不匹配返回 (None, None)。"""
    parts = topic.split("/")
    if len(parts) == 3 and parts[0] == root:
        return parts[1], parts[2]
    return None, None
