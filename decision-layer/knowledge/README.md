# 决策层知识点索引

本项目(决策层/后端)涉及的知识点整理。每个知识点单独一个文件,结构统一为:**概念 → 关键点 → 项目中的位置 → 易错点 → 延伸学习**。

| # | 知识点 | 难度 | 项目中的位置 | 详情 |
| --- | --- | --- | --- | --- |
| 1 | Python 语言与工程习惯 | ★★☆ | 全项目 | [python.md](python.md) |
| 2 | 状态机设计 | ★★★ | `decision_layer/state_machine.py` | [state-machine.md](state-machine.md) |
| 3 | MQTT 协议 | ★★★ | `decision_layer/mqtt_client.py` / `topics.py` | [mqtt.md](mqtt.md) |
| 4 | 规则引擎模式 | ★★☆ | `decision_layer/rules.py` | [rule-engine.md](rule-engine.md) |
| 5 | SQLite 数据库 | ★★☆ | `decision_layer/storage.py` | [sqlite.md](sqlite.md) |
| 6 | 多线程与去抖 | ★★★ | `decision_layer/state_machine.py` | [threading.md](threading.md) |
| 7 | 单元测试 | ★★☆ | `tests/test_state_machine.py` | [testing.md](testing.md) |

## 建议学习路线

1. **先通读** [python.md](python.md),确保看懂代码里的 dataclass、typing、logging。
2. **重点吃透** [state-machine.md](state-machine.md) 和 [mqtt.md](mqtt.md) —— 这是决策层的两块核心。
3. **结合代码** 看 [rule-engine.md](rule-engine.md) 与 [sqlite.md](sqlite.md),理解"状态"与"决策"为何分离。
4. **补工程能力** 看 [threading.md](threading.md) 与 [testing.md](testing.md),这两个是面试常问、实际项目必用。

> 各文件中的"项目中的位置"均以 `decision-layer/` 为项目根目录。
