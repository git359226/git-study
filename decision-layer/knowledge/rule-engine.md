# 4. 规则引擎模式

## 概念

**规则引擎**把"业务判断"从"状态维护"里拆出来:状态机只负责记录"现在是什么状态",规则引擎负责"看到某个状态/事件,该做什么动作"。

好处:加规则、改规则只动 `rules.py`,不碰状态机的底层逻辑,职责清晰、好测试。

## 关键点

- **上下文对象(ctx)**:规则方法接收状态机本身当参数(`def on_room_vacated(self, ctx)`),通过 ctx 读状态、调动作。这叫"鸭子类型"——不强制类型,只要对象有需要的属性和方法即可。
- **规则 = 触发条件 + 动作**,例如:
  - 条件:`occupied` 从 0→1 → 动作:`turn_lights_on()`
  - 条件:无人 + 夜间 + 窗开 → 动作:`raise_alarm("window_open_night", ...)`
- **时间窗口判断**:夜间告警用 `night_start`/`night_end`,并处理跨午夜(`22:00 → 06:00`)。

## 项目中的位置

- `decision_layer/rules.py`
  - `on_room_occupied()` / `on_room_vacated()`:进入/离开
  - `on_window_change()` / `on_door_change()`:门窗事件(仅夜间无人告警)
  - `on_node_offline()`:离线告警
  - `_is_night()`:跨午夜的夜间判定

## 易错点

- **规则别去改状态**:门窗状态由状态机更新,规则只读 `ctx.occupied` 做判断。若规则里也改状态,会出现两处写同一数据。
- **告警要防重复**:同一事件反复上报会反复告警。本项目靠"只在边沿触发"(状态变化时才调用规则)来天然去重。
- **时间比较**:`datetime.time` 跨午夜不能简单 `start <= now <= end`,要拆成"`now >= start or now <= end`"。

## 延伸学习

- 概念:搜索"规则引擎 Rule Engine" / "生产规则 Rete 算法"(了解即可)
- 进阶:复杂规则可用 [durable-rules](https://github.com/jruizgit/rules) 等库,但本项目手写更直观
