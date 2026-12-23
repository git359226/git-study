# 3. MQTT 协议

## 概念

MQTT 是物联网最常用的轻量消息协议,基于 **发布/订阅(Pub/Sub)** 模型:

- **Broker(代理)**:消息中转站(本项目用 mosquitto)。
- **Topic(主题)**:消息的分类地址,用 `/` 分层,如 `lab/presence-1/presence`。
- **发布(Publish)/订阅(Subscribe)**:节点把数据发到某 topic,关心的一方订阅该 topic 就能收到。

与"点对点"不同,发布者不关心谁在听,订阅者不关心谁在发 —— 这正是本项目"节点与后端解耦"的关键。

## 关键点

- **通配符**:`+` 匹配单层,`#` 匹配多层。本项目订阅 `lab/+/+` 一次收齐所有节点的遥测。
- **QoS(服务质量)**:0 最多一次 / 1 至少一次 / 2 恰好一次。本项目用默认 QoS 0 即可。
- **LWT(遗嘱消息)**:节点连接时登记一条"遗嘱",异常掉线时由 broker 代发,用来上报离线(`lab/{node}/status` `{"online":false}`)。
- **retain(保留消息)**:让新订阅者立刻拿到最后一条状态,适合"状态快照"类消息。
- **断线重连**:paho 默认自动重连,`on_connect` 里要重新订阅(重连后订阅不保留)。

## 项目中的位置

- Topic 约定:`decision_layer/topics.py`
- 客户端封装:`decision_layer/mqtt_client.py`
  - `_on_connect()`:连接后订阅
  - `_on_message()`:解析 topic → 交给状态机
  - `publish()`:统一 JSON 序列化后发布

## 易错点

- **重连后要重新 subscribe**:订阅只对当前连接有效,`on_connect` 里订阅能保证每次连上都订阅。
- **消息是字符串**:收到的是 bytes,要 `decode` 再 `json.loads`,坏 JSON 要兜底。
- **topic 拼错一个层级就收不到**:`lab/node/control/light` 是 3 层,别和遥测的 2 层混。
- **client_id 不能重复**:两个客户端用同一 id 会互相踢下线。

## 延伸学习

- 官方教程:[MQTT Essentials](https://www.hivemq.com/mqtt-essentials/)
- 调试工具:命令行 `mosquitto_sub` / `mosquitto_pub`,图形工具 [MQTTX](https://mqttx.app/)
