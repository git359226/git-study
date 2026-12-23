# 5. SQLite 数据库

## 概念

SQLite 是**嵌入式关系数据库**:单文件、零配置、无需服务器,非常适合树莓派这类边缘设备。用 SQL 增删改查,支持事务、索引。

## 关键点

- **表设计**:本项目 5 张表 —— 事件日志、在场周期、设备能耗、告警、节点状态(见 README「数据存储」一节)。
- **时间用浮点时间戳**(`time.time()` 的秒),统计时直接做区间裁剪,简单高效。
- **事务**:`INSERT/UPDATE` 后要 `commit()` 才落盘。
- **线程安全**:SQLite 默认连接不能跨线程共享,本项目用 `check_same_thread=False` + 一把 `threading.Lock` 包住所有读写。
- **统计 SQL**:
  - 使用率 = 在场时长 / 窗口时长(在 Python 里做区间裁剪)
  - 能耗 = Σ(功率 × 时长 / 3600),单位瓦时 Wh

## 项目中的位置

- `decision_layer/storage.py`
  - `_SCHEMA`:建表语句
  - `start_occupancy()` / `end_occupancy()`:在场周期
  - `start_device_usage()` / `end_device_usage()`:能耗时段
  - `usage_rate()` / `energy_total()`:统计

## 易错点

- **忘 commit**:写操作不 commit 就关进程,数据丢失。
- **并发写**:多个线程同时写会报 `database is locked`,所以加锁串行化。
- **SQL 注入**:拼接 SQL 要用 `?` 占位符传参(本项目全部用占位符),永远不要 `f"INSERT ... '{x}'"`。
- **能耗计算单位**:`瓦 × 秒 ÷ 3600 = 瓦时`,别把秒直接当小时用。

## 延伸学习

- 教程:[SQLite 官方文档](https://www.sqlite.org/docs.html)、[Python sqlite3](https://docs.python.org/3/library/sqlite3.html)
- 可视化:DB Browser for SQLite 打开 `lab.db` 查看表数据
