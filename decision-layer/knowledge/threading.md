# 6. 多线程与去抖

## 概念

决策层要同时干几件事:收 MQTT 消息(paho 后台线程)、判空去抖(定时器)、周期心跳(看门狗线程)。这些都靠 Python 标准库 `threading`。

## 关键点

- **`threading.Thread`**:后台跑循环任务。`daemon=True` 让主程序退出时它自动结束,不卡住进程。
- **`threading.Timer`**:延时执行一次,适合"去抖"。到点自动调回调。
- **`threading.Event`**:线程间信号,`set()`/`wait()`/`is_set()`。本项目用它优雅停止看门狗。
- **`threading.Lock`**:互斥锁,`with lock:` 保证同一时刻只有一个线程写 SQLite。
- **去抖实现**:
  ```
  收到 presence=false → 启动 Timer(5s)
      ├─ 5s 内又收到 presence=true → cancel Timer(视为仍有人)
      └─ 5s 内一直 false → 判定无人
  ```

## 项目中的位置

- `decision_layer/state_machine.py`:`_schedule_vacancy()` / `_cancel_vacancy_timer()` / `_on_vacancy_timeout()`
- `decision_layer/main.py`:`watchdog()` 看门狗线程 + `threading.Event`
- `decision_layer/storage.py`:`threading.Lock` 串行化数据库访问

## 易错点

- **竞态条件(Race Condition)**:两个线程同时改一个变量,结果不确定。共享状态要么加锁,要么只让一个线程写。
- **锁不可重入**:`threading.Lock` 是普通锁,同一线程再 `acquire` 会死锁;嵌套锁场景要用 `threading.RLock`。本项目把"假设已持锁"的辅助逻辑都放在 `with lock:` 内部、不再加锁,就是避开这个坑。
- **Timer 引用要保存**:不保存 `Timer` 对象就没办法 `cancel()`,去抖就无法取消。
- **GIL**:Python 多线程不适合 CPU 密集计算,但对本项目这种 IO/等待型任务完全够用。

## 延伸学习

- 官方文档:[threading](https://docs.python.org/3/library/threading.html)
- 概念:搜索"竞态条件 / 线程安全 / 生产者消费者模型"
- 进阶:真正的并行用 `multiprocessing`,异步 IO 用 `asyncio`(本项目用不到)
