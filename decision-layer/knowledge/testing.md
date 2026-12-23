# 7. 单元测试

## 概念

**单元测试**验证单个模块/函数的行为是否符合预期,不依赖外部环境。跑得快、能自动回归,改代码后一键确认没改坏。

本项目用标准库 `unittest`,**不依赖 MQTT broker**:用内存 SQLite(`:memory:`)和"假网关"替代真实依赖。

## 关键点

- **`unittest.TestCase`**:每个 `test_*` 方法是一个用例,用 `assertXxx` 断言结果。
- **测试隔离**:每个用例新建一套状态机,互不影响。
- **用假对象替代外部依赖(Test Double)**:
  ```python
  class FakeGateway:
      def __init__(self):
          self.published = []
      def publish(self, topic, payload, retain=False):
          self.published.append((topic, payload))
  ```
  这样不连 broker 也能断言"是否发布了控制指令"。
- **可测性设计**:状态机构造时注入 `storage` / `gateway`,而不是在内部 new,所以测试能塞假对象 —— 这叫"依赖注入"。

## 项目中的位置

- `tests/test_state_machine.py`
  - 进入开灯、存在判定、去抖、最后一人离开、关窗提醒、手动命令、统计

## 易错点

- **依赖真实环境**:测试里连真 broker、写真文件会导致测试脆弱、不可重复。一律注入假对象/内存库。
- **只测 happy path**:也要测边界(如"去抖窗口内不算离开""计数被清零")。
- **测试运行命令**:要加 `-t .` 指定顶层目录,否则 import 找不到包:
  ```bash
  python -m unittest discover -s tests -t . -v
  ```

## 延伸学习

- 官方文档:[unittest](https://docs.python.org/3/library/unittest.html)
- 进阶框架:pytest(写法更简洁,推荐后续引入)
- 概念:搜索"依赖注入 / Test Double / Mock"
