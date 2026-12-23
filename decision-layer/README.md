# 智慧实验室 · 决策层 / 后端

> 对应 **⑤ 决策层/后端岗**。本文档面向决策层开发者与联调伙伴,覆盖环境安装、设计思路、接口契约、运行步骤与排障方法。
>
> **如果你是第一次收到这个文件夹,直接跳到 [§4 安装与环境准备](#4-安装与环境准备) 即可。**

---

## 目录

1. [项目定位](#1-项目定位)
2. [系统架构与数据流](#2-系统架构与数据流)
3. [目录结构](#3-目录结构)
4. [安装与环境准备](#4-安装与环境准备)
5. [运行决策层](#5-运行决策层)
6. [配置参考](#6-配置参考)
7. [MQTT 接口契约](#7-mqtt-接口契约)
8. [状态机设计](#8-状态机设计)
9. [规则引擎](#9-规则引擎)
10. [数据存储(SQLite)](#10-数据存储sqlite)
11. [联调与验证](#11-联调与验证)
12. [测试](#12-测试)
13. [常见问题(FAQ)](#13-常见问题faq)
14. [待与团队对齐的事项](#14-待与团队对齐的事项)
15. [知识点索引](#15-知识点索引)

---

## 1. 项目定位

依据《智慧实验室方案.docx》,决策层是系统"大脑"的核心部分:把感知层采集的数据,按规则转成控制层的动作,并把使用过程沉淀为可统计的数据。三大职责:

| 职责 | 说明 |
| --- | --- |
| **Python 规则引擎** | 人来灯亮、人走灯灭、离场关窗提醒、异常告警 |
| **状态机** | 维护"当前在场人数",判断"最后一人离开" |
| **SQLite 存储与统计** | 使用记录、能耗统计、使用率报表 |

三阶段目标对照:

| 阶段 | 时间 | 决策层目标 | 本项目对应实现 |
| --- | --- | --- | --- |
| 一:最小闭环 | 2 周 | 单条规则跑通(有人→开灯、无人→关灯) | 状态机 + 存在/门/窗事件 + 灯控指令下发 |
| 二:全量部署 | 3–4 周 | 多规则 + 在场计数(人体存在 + RFID 计数) | RFID 进出计数 + 存在传感器去抖判空 + 关窗提醒 |
| 三:智能管理 | 视进度 | 报表 + 异常告警 | SQLite 使用率/能耗统计 + 夜间异常开门告警 + 节点离线告警 |

---

## 2. 系统架构与数据流

决策层在四层架构中的位置:

```
┌───────────┐   ┌────────────┐   ┌──────────────────┐   ┌───────────┐
│ 感知层     │   │ 网关/通信   │   │  决策层(本项目)    │   │ 服务层     │
│ ESP8266   │──▶│ mosquitto  │──▶│ MQTT 订阅/解析    │──▶│ Flask 面板 │
│ 传感器节点 │   │ (broker)   │   │ 状态机 → 规则引擎  │   │ 订阅 system│
└───────────┘   └────────────┘   │ SQLite 存储       │   └───────────┘
                                │ 发布控制指令        │
┌───────────┐                   └────────┬─────────┘
│ 控制层     │◀───────────────────────────┘
│ 灯/插座    │   MQTT 控制指令
└───────────┘
```

**数据流四步:**

1. 感知层节点经 MQTT 上报 → broker → 决策层订阅 `lab/+/+`
2. 决策层解析消息 → 更新状态机 → 触发规则引擎 → 写 SQLite
3. 决策层下发控制 `lab/{node}/control/light|outlet` → 控制层执行
4. 决策层发布 `lab/system/state|reminder|alarm` → 服务层面板展示

**一次"进入→离开"的完整时序:**

```
感知节点                决策层                        控制层/服务层
   |-- rfid enter ------->| occupancy=1, occupied=true |
   |-- presence true ---->| 开灯                         |
   |                      |-- control/light on ------->| 灯亮
   |                      |-- system/state ----------->| 面板刷新(在场=1)
   |-- presence false --->| 启动去抖计时(默认 5s)       |
   |-- rfid exit -------->| occupancy=0                 |
   |  (去抖超时后)         | 判空:关灯+断电+关窗提醒       |
   |                      |-- control/light off ------>| 灯灭
   |                      |-- system/reminder -------->| 面板提醒
```

---

## 3. 目录结构

```
decision-layer/
├── run.py                        # 启动入口: python run.py
├── config.example.json           # 配置示例,复制为 config.json 使用
├── requirements.txt              # 依赖清单(仅 paho-mqtt)
├── README.md                     # 本文档
├── knowledge/                    # 知识点整理(学习参考)
├── decision_layer/               # 核心包
│   ├── __init__.py
│   ├── main.py                   # 装配、启动、看门狗线程、优雅退出
│   ├── config.py                 # 配置加载(默认值 + JSON 覆盖)
│   ├── topics.py                 # MQTT Topic 约定(接口契约)
│   ├── models.py                 # 遥测消息数据模型与解析
│   ├── mqtt_client.py            # MQTT 网关(订阅/发布/自动重连)
│   ├── state_machine.py          # 状态机(在场人数/有人判定/去抖)
│   ├── rules.py                  # 规则引擎(决策逻辑)
│   └── storage.py                # SQLite 存储与统计查询
├── simulator/
│   └── simulator.py              # 离线联调模拟器(无需硬件)
└── tests/
    └── test_state_machine.py     # 单元测试(8 个用例)
```

---

## 4. 安装与环境准备

### 4.1 需要装什么

| 软件 | 用途 | 是否必装 |
| --- | --- | --- |
| **Python 3.8+** | 运行决策层程序 | ✅ 必装 |
| **pip** | 安装 Python 依赖 | ✅ 随 Python 自带 |
| **mosquitto** | MQTT 消息代理(broker) | ✅ 联调必装(只跑单元测试可跳过) |
| MQTTX(可选) | 图形化 MQTT 调试工具 | 建议装,看消息很方便 |
| DB Browser for SQLite(可选) | 图形化查看数据库 | 建议装,看统计结果 |

### 4.2 安装 Python

**Windows:**

1. 打开 <https://www.python.org/downloads/>,下载 Python 3.8 及以上版本安装包。
2. 安装时**务必勾选 "Add python.exe to PATH"**,其余默认下一步即可。
3. 验证(打开 cmd / PowerShell):
   ```bash
   python --version
   # 应输出类似 Python 3.11.x
   pip --version
   ```

**Linux(树莓派 / Ubuntu):**

```bash
sudo apt update
sudo apt install python3 python3-pip
python3 --version
```

**macOS:**

```bash
brew install python
python3 --version
```

### 4.3 获取项目代码

项目当前是一个普通文件夹(尚未用 git 托管),任选一种:

- **直接拷贝**:把整个 `decision-layer/` 文件夹复制过去;
- **压缩包**:打包成 zip 后发送、解压;
- 以后如果放进 git 仓库,则用 `git clone <仓库地址>`。

### 4.4 安装 Python 依赖

进入项目文件夹,执行:

```bash
cd decision-layer
pip install -r requirements.txt
```

> 依赖只有 `paho-mqtt`(MQTT 客户端库),兼容 1.x 与 2.x。

### 4.5 安装 MQTT broker(mosquitto)

决策层靠 mosquitto 与各节点通信。树莓派上的 mosquitto 由 ④网关岗 部署,本地联调可自行安装:

**Windows:**

1. 打开 <https://mosquitto.org/download/>,下载 Windows 安装包并安装(装完会自带 `mosquitto.exe`)。
2. 启动一个 broker(前台运行,按 Ctrl+C 停止):
   ```bash
   mosquitto -p 1883
   ```
   > 若提示找不到命令,把 mosquitto 安装目录(通常 `C:\Program Files\mosquitto`)加入 PATH,或用完整路径运行。

**Linux:**

```bash
sudo apt install mosquitto
mosquitto -p 1883
```

**macOS:**

```bash
brew install mosquitto
mosquitto -p 1883
```

### 4.6 验证环境(不连硬件、不连 broker)

跑一遍单元测试,8 个用例全绿就说明 Python 环境和代码都 OK:

```bash
cd decision-layer
python -m unittest discover -s tests -t . -v
```

看到 `OK`(8 个测试通过)即可进入下一步。

---

## 5. 运行决策层

### 5.1 准备配置

```bash
cp config.example.json config.json   # Windows 用: copy config.example.json config.json
```

按需修改 `config.json`(字段含义见 [§6](#6-配置参考))。默认连 `localhost:1883` 的 mosquitto,通常无需改动。

### 5.2 启动决策层

```bash
python run.py -c config.json
```

看到类似日志即启动成功:

```
decision.mqtt INFO  已连接 MQTT broker localhost:1883
decision INFO       决策层已启动: 订阅 lab, 数据库 lab.db
```

### 5.3 联调(无硬件,用模拟器)

另开一个终端,发模拟消息:

```bash
python -m simulator.simulator --scenario enter_leave   # 进入→离开
python -m simulator.simulator --scenario window_open   # 开窗→离开(触发关窗提醒)
python -m simulator.simulator --scenario all           # 依次跑前两个
```

### 5.4 手动发消息调试

```bash
# 订阅所有消息,观察决策层上下行
mosquitto_sub -t 'lab/#' -v

# 模拟有人进入
mosquitto_pub -t lab/presence-1/presence -m '{"presence": true}'
mosquitto_pub -t lab/rfid-1/rfid -m '{"card_id":"A1","action":"enter"}'

# 模拟离开
mosquitto_pub -t lab/presence-1/presence -m '{"presence": false}'
mosquitto_pub -t lab/rfid-1/rfid -m '{"card_id":"A1","action":"exit"}'

# 手动开/关灯(经决策层,保持状态一致)
mosquitto_pub -t lab/system/command -m '{"action":"set_light","on":true}'
```

---

## 6. 配置参考

`config.json` 全部字段:

| 字段 | 默认值 | 说明 |
| --- | --- | --- |
| `mqtt_host` | `localhost` | MQTT broker 地址 |
| `mqtt_port` | `1883` | MQTT 端口 |
| `mqtt_username` | `""` | 用户名(空则不鉴权) |
| `mqtt_password` | `""` | 密码 |
| `mqtt_client_id` | `decision-layer` | 客户端 ID(broker 内需唯一) |
| `topic_root` | `lab` | 主题根前缀 |
| `db_path` | `lab.db` | SQLite 文件路径(可用 `:memory:` 测试) |
| `presence_debounce_seconds` | `5.0` | 存在传感器判空的去抖时长(秒) |
| `night_start` | `22:00` | 夜间告警窗口起点 |
| `night_end` | `06:00` | 夜间告警窗口终点(支持跨午夜) |
| `light_watts` | `12.0` | 灯功率(瓦),用于能耗估算 |
| `outlet_watts` | `100.0` | 插座功率(瓦),用于能耗估算 |
| `system_state_interval_seconds` | `10.0` | 状态周期性发布间隔(秒) |
| `node_offline_timeout_seconds` | `60.0` | 节点超时未上报判离线(秒) |
| `device_nodes` | `{"light":[],"outlet":[]}` | 灯/插座对应节点 id;留空则广播给所有已知节点 |
| `log_level` | `INFO` | 日志级别(`DEBUG`/`INFO`/`WARNING`/`ERROR`) |

---

## 7. MQTT 接口契约

完整定义见 [decision_layer/topics.py](decision_layer/topics.py) 顶部注释。**命名以 ①架构岗 接口文档为准,改 topics.py 一处即可全局生效。**

| 方向 | Topic | 载荷示例 | 说明 |
| --- | --- | --- | --- |
| 节点→中枢 | `lab/{node}/presence` | `{"presence": true, "distance_cm": 80}` | LD2410 人体存在 |
| 节点→中枢 | `lab/{node}/door` | `{"open": true}` | 门状态(干簧管) |
| 节点→中枢 | `lab/{node}/window` | `{"open": true}` | 窗状态(干簧管) |
| 节点→中枢 | `lab/{node}/temp_humidity` | `{"temperature_c": 25.5, "humidity_pct": 60}` | 环境温湿度 |
| 节点→中枢 | `lab/{node}/rfid` | `{"card_id": "A1B2C3D4", "action": "enter"}` | RFID 进出,`action` 为 `enter`/`exit` |
| 节点→中枢 | `lab/{node}/status` | `{"online": false}` | LWT 遗嘱消息,离线时由 broker 转发 |
| 中枢→节点 | `lab/{node}/control/light` | `{"on": true}` | 灯控 |
| 中枢→节点 | `lab/{node}/control/outlet` | `{"on": false}` | 插座断电 |
| 中枢→服务层 | `lab/system/state` | `{"occupancy": 3, "lights_on": true, ...}` | 全量状态快照 |
| 中枢→服务层 | `lab/system/reminder` | `{"message": "...", "ts": ...}` | 提醒(如离场关窗) |
| 中枢→服务层 | `lab/system/alarm` | `{"alarm_type": "...", "message": "...", "node_id": ...}` | 告警 |
| 服务层→中枢 | `lab/system/command` | `{"action": "set_light", "on": true}` | 面板手动控制 |

**为什么手动控制也走决策层?** 让决策层成为控制的唯一权威,保证"面板点的开关"与"状态机里的状态"始终一致;否则面板直接发控制指令,决策层状态会失同步。

---

## 8. 状态机设计

### 8.1 状态变量

| 变量 | 类型 | 含义 |
| --- | --- | --- |
| `occupancy` | int | RFID 进出计数 |
| `presence` | bool | 存在传感器(去抖后)是否有人 |
| `occupied` | bool | 派生量:房间是否有人 |
| `lights_on` / `outlets_on` | bool | 灯/插座当前状态 |
| `window_states` / `door_states` | dict | 各节点门窗状态 |
| `temp_humidity` | dict | 各节点温湿度 |

### 8.2 核心公式与转移

```
occupied = presence(去抖后) OR occupancy > 0
```

| 转移 | 触发 | 动作 |
| --- | --- | --- |
| 无人 → 有人 | RFID `enter` 或 `presence=true` | 开灯,记录在场周期起点 |
| 有人 → 无人 | 判空(见下) | 关灯、插座断电、关窗提醒,记录在场周期终点 |

### 8.3 "最后一人离开"判定策略(重点)

存在传感器(LD2410)对"有没有人"最可靠,RFID 负责计数与身份。两者结合:

- **进入**:RFID `enter` 或 `presence=true` 都立即判为有人。
- **判空**:`presence=false` 需连续持续 `presence_debounce_seconds`(默认 5s)才可信(避免人短暂离场误判)。
- **计数纠偏**:若去抖后判空时 RFID 计数仍 > 0,说明有人漏刷出门卡,此时**以存在传感器为准把计数清零**,并记一条告警日志,防止房间永远判不空、灯永远不关。

### 8.4 去抖(Debounce)

```
presence=false ──┐
                 ├─ 启动 threading.Timer(5s)
                 │     └─ 5s 内若 presence 又为 true → 取消定时器(视为仍有人)
                 │     └─ 5s 内一直 false → 判定无人,判空
```

实现见 [state_machine.py](decision_layer/state_machine.py) 的 `_on_presence` / `_schedule_vacancy` / `_on_vacancy_timeout`。

---

## 9. 规则引擎

规则逻辑集中在 [rules.py](decision_layer/rules.py),状态机只负责"状态",规则引擎负责"决策"。

| 规则 | 触发条件 | 动作 | 阶段 |
| --- | --- | --- | --- |
| 人来灯亮 | `occupied` 0→1 | 开灯 + 记录能耗起点 | 一 |
| 人走灯灭 | `occupied` 1→0 | 关灯 + 结算能耗 | 一 |
| 离场断电 | `occupied` 1→0 | 插座断电(默认策略,手动可恢复) | 三 |
| 离场关窗提醒 | `occupied` 1→0 且存在开窗 | 发 `system/reminder` | 二/三 |
| 夜间开窗告警 | 无人 + 夜间窗口 + 窗开 | 发 `system/alarm` | 三 |
| 夜间开门告警 | 无人 + 夜间窗口 + 门开 | 发 `system/alarm` | 三 |
| 节点离线告警 | LWT `online=false` 或超时未上报 | 发 `system/alarm` | 三 |

> 夜间窗口由 `night_start` / `night_end` 定义,支持跨午夜(如 22:00 → 06:00)。

---

## 10. 数据存储(SQLite)

实现见 [storage.py](decision_layer/storage.py)。共 5 张表:

| 表 | 字段 | 用途 |
| --- | --- | --- |
| `events` | `id, ts, kind, node_id, payload` | 所有原始事件日志 |
| `occupancy_periods` | `id, started_at, ended_at, duration_s` | 在场时段(用于使用率) |
| `device_usage` | `id, device, node_id, started_at, ended_at, duration_s, watts, energy_wh` | 设备用电时段(用于能耗) |
| `alarms` | `id, ts, alarm_type, node_id, message, acknowledged` | 提醒/告警记录 |
| `node_status` | `node_id, online, last_seen` | 节点在线状态与最后心跳 |

**统计查询示例:**

```python
import time
from decision_layer.storage import Storage

s = Storage("lab.db")
day = 24 * 3600
now = time.time()
print("近24小时使用率: %.2f%%" % (s.usage_rate(now - day, now) * 100))
print("近24小时能耗: %.3f Wh" % s.energy_total(now - day, now))
for e in s.recent_events(20):
    print(e)
```

- `usage_rate(start, end)`:在场总时长 / 窗口时长(0~1)
- `energy_total(start, end)`:Σ(功率 × 时长 / 3600),单位瓦时 Wh

---

## 11. 联调与验证

### 11.1 模拟器场景

| 场景 | 命令 | 预期现象 |
| --- | --- | --- |
| 进入→离开 | `--scenario enter_leave` | 灯开→灯灭,`system/state` 人数 1→0 |
| 开窗→离开 | `--scenario window_open` | 离开时发 `system/reminder` 关窗提醒 |
| 夜间开窗 | `--scenario night_alarm` | 处于夜间窗口时发 `system/alarm` |

### 11.2 查看数据库

```bash
python -c "import sqlite3; print(sqlite3.connect('lab.db').execute('select * from events order by id desc limit 10').fetchall())"
```

或用图形工具(如 DB Browser for SQLite)打开 `lab.db`。

---

## 12. 测试

```bash
python -m unittest discover -s tests -t . -v
```

8 个用例覆盖:进入开灯、存在判定、去抖、最后一人离开关灯断电、关窗提醒、手动命令、使用率/能耗统计。测试不依赖 MQTT broker(用内存 SQLite + 假网关)。

---

## 13. 常见问题(FAQ)

**Q: 启动报 `ModuleNotFoundError: paho`?**
先 `pip install -r requirements.txt`。项目对 paho 1.x / 2.x 均兼容。

**Q: `python` 命令找不到?**
Windows 装 Python 时没勾 "Add python.exe to PATH"。重装勾上,或改用 `py` 命令。

**Q: 决策层收不到节点消息?**
检查三点:broker 是否启动;节点与决策层 `mqtt_host`/`topic_root` 是否一致;用 `mosquitto_sub -t 'lab/#' -v` 看节点消息是否真的发到了 broker。

**Q: 灯一直不关?**
多半是 RFID 计数没归零(漏刷出门卡)。本设计已用存在传感器兜底:判空后自动清零计数。确认 `presence_debounce_seconds` 配置合理、存在节点确实上报了 `presence:false`。

**Q: 夜间告警不触发?**
`night_start`/`night_end` 是字符串 `HH:MM` 格式;且规则要求"无人 + 夜间"才告警,白天无人开门不算。

**Q: 控制指令没发到灯节点?**
默认 `device_nodes` 为空 → 广播给所有已知节点。生产环境建议在 `config.json` 显式写 `"light": ["light-1"]` 定向下发。

---

## 14. 待与团队对齐的事项

- **MQTT Topic 命名**:采用 `lab/{node}/{kind}`,以 ①架构岗 接口文档为准,改 [topics.py](decision_layer/topics.py) 一处即可。
- **节点与设备映射**:`device_nodes` 留空广播(开发期),生产显式指定。
- **插座恢复策略**:当前离场断电后不自动恢复,需面板手动开;如需"再有人自动上电",在 `rules.py` 的 `on_room_occupied` 里加一行 `ctx.outlets_on = True` 即可。

---

## 15. 知识点索引

本项目涉及的知识点(概念、用法、易错点、学习资源)整理在 [knowledge/](knowledge/README.md),按需查阅。
