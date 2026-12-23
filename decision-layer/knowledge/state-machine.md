# 2. 状态机设计

## 概念

**有限状态机(FSM)**:系统在有限个"状态"之间,依据"事件"发生"转移",并在转移时执行"动作"。

```
状态 A --事件--> 状态 B(转移时执行动作)
```

决策层的核心状态机是"在场判定":把分散的传感器事件,归纳成一个稳定的布尔量 —— **房间现在有没有人**。

## 关键点

- **状态变量**:`occupancy`(RFID 计数)、`presence`(存在传感器,去抖后)、`occupied`(派生结果)。
- **派生状态**:`occupied = presence or occupancy > 0`。不要凭空多存一份,而是从源数据推导,避免不一致。
- **转移与动作**:
  - `0 → 1`(有人进入):开灯、记录在场起点
  - `1 → 0`(最后一人离开):关灯、断电、关窗提醒、记录在场终点
- **去抖(Debounce)**:传感器可能抖动,`presence=false` 要连续一段时间才采信,防止误判空。
- **多源纠偏**:存在传感器与 RFID 计数可能矛盾(漏刷卡),约定一个"权威源"(存在传感器)来兜底清零。

## 项目中的位置

- `decision_layer/state_machine.py`
  - `_recompute_occupied()`:核心公式与转移
  - `_on_presence()` / `_schedule_vacancy()` / `_on_vacancy_timeout()`:去抖
  - `_on_rfid()`:计数
  - `_on_occupied()` / `_on_vacated()`:转移动作

## 易错点

- **状态只在一处写**:所有对 `occupied` 的修改都走 `_recompute_occupied()`,不要散落各处直接赋值,否则状态会乱。
- **转移要比较新旧**:`if new == old: return` 防止重复触发(否则每次心跳都重复开灯)。
- **去抖计时器要能取消**:有人重新出现时必须 `cancel()` 掉"判空"定时器,否则会出现"人来了却把灯关了"。

## 延伸学习

- 概念入门:搜索"有限状态机 FSM" / "Mealy vs Moore"
- 更工程化:状态机库 [transitions](https://github.com/pytransitions/transitions)(本项目手写即可,但理解它能帮你进阶)
