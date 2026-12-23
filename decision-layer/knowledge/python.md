# 1. Python 语言与工程习惯

## 概念

本项目用 Python 3 编写,大量使用现代写法:数据类、类型标注、标准库模块化、结构化日志。

## 关键点

- **`dataclass`**:用 `@dataclass` 定义数据对象,自动生成 `__init__` 等,省样板代码。
  ```python
  from dataclasses import dataclass

  @dataclass
  class PresenceReading:
      node_id: str
      presence: bool
      distance_cm: int = None
  ```
- **类型标注 (`typing`)**:`Optional[int]`、`Union[A, B]`、`dict[str, bool]` 等,让函数签名自文档化。
- **枚举 (`enum.Enum`)**:给固定取值起名字,避免魔法字符串。本项目模型用字符串常量 `kind` 区分类型。
- **异常处理**:解析外部输入(JSON)时用 `try/except` 兜底,坏数据返回 `None` 而不是崩溃。
- **日志 (`logging`)**:用 `logging.getLogger(__name__)` 分级输出,而非 `print`。生产环境可重定向到文件。
- **包与模块**:`decision_layer/` 是一个包(有 `__init__.py`),`from . import topics` 是包内相对导入。

## 项目中的位置

- 数据模型:`decision_layer/models.py`(dataclass + 类型标注 + 解析函数)
- 配置:`decision_layer/config.py`(dataclass + JSON 覆盖)
- 日志:贯穿各模块的 `logging.getLogger(...)`

## 易错点

- **可变默认参数**:`def f(d={})` 会共享同一个 dict。dataclass 里的 dict/list 默认值必须用 `field(default_factory=...)`,否则会报错(本项目的 `Config.device_nodes` 就是例子)。
- **`import` 相对/绝对**:包内用 `from . import x`;直接跑脚本时 `from decision_layer.xxx` 需要项目根在 `sys.path` 上。
- **`bool("false")` 是 `True`**:本项目 `models._as_bool` 专门处理了字符串 `"false"`/`"0"` 等,避免把 `"false"` 当成真。

## 延伸学习

- 官方文档:[dataclasses](https://docs.python.org/3/library/dataclasses.html)、[logging](https://docs.python.org/3/howto/logging.html)
- 推荐读一遍 [PEP 484 类型标注](https://peps.python.org/pep-0484/) 的概念部分
