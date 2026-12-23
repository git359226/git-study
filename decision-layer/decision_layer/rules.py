"""规则引擎:纯决策逻辑,依据状态机上下文(ctx)产生动作。

ctx 需具备:
    - lights_on / outlets_on / occupied / window_states / door_states 等状态
    - turn_lights_on() / turn_lights_off() / power_off_outlets()
    - remind(message) / raise_alarm(alarm_type, message, node_id)
    - config(含 night_start / night_end)
"""
import datetime


class RuleEngine:
    def __init__(self, config):
        self.config = config

    # ---- 进入 / 离开 ----
    def on_room_occupied(self, ctx):
        """有人进入:开灯。"""
        if not ctx.lights_on:
            ctx.turn_lights_on()

    def on_room_vacated(self, ctx):
        """最后一人离开:关灯 + 断电 + 离场关窗提醒。"""
        if ctx.lights_on:
            ctx.turn_lights_off()
        ctx.power_off_outlets()
        open_windows = [n for n, v in ctx.window_states.items() if v]
        if open_windows:
            ctx.remind("离场关窗提醒:窗户仍开启(" + ", ".join(sorted(open_windows)) + ")")

    # ---- 门 / 窗事件(状态由状态机更新,这里只做告警判定) ----
    def on_window_change(self, ctx, node_id, is_open):
        if is_open and not ctx.occupied and self._is_night():
            ctx.raise_alarm("window_open_night", "夜间窗户开启: " + node_id, node_id)

    def on_door_change(self, ctx, node_id, is_open):
        if is_open and not ctx.occupied and self._is_night():
            ctx.raise_alarm("door_open_night", "夜间门开启: " + node_id, node_id)

    # ---- 节点离线 ----
    def on_node_offline(self, ctx, node_id):
        ctx.raise_alarm("node_offline", "节点离线: " + node_id, node_id)

    # ---- 辅助 ----
    def _is_night(self):
        now = datetime.datetime.now().time()
        sh, sm = self._parse(self.config.night_start)
        eh, em = self._parse(self.config.night_end)
        start = datetime.time(sh, sm)
        end = datetime.time(eh, em)
        if start <= end:
            return start <= now <= end
        return now >= start or now <= end  # 跨午夜

    @staticmethod
    def _parse(value):
        h, m = str(value).split(":")
        return int(h), int(m)
