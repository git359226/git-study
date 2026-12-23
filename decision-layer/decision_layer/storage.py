"""SQLite 存储:事件、在场周期、能耗、告警,以及统计查询。"""
import json
import sqlite3
import threading
import time

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    kind TEXT NOT NULL,
    node_id TEXT,
    payload TEXT
);
CREATE TABLE IF NOT EXISTS occupancy_periods (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at REAL NOT NULL,
    ended_at REAL,
    duration_s REAL
);
CREATE TABLE IF NOT EXISTS device_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device TEXT NOT NULL,
    node_id TEXT,
    started_at REAL NOT NULL,
    ended_at REAL,
    duration_s REAL,
    watts REAL,
    energy_wh REAL
);
CREATE TABLE IF NOT EXISTS alarms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    alarm_type TEXT NOT NULL,
    node_id TEXT,
    message TEXT,
    acknowledged INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS node_status (
    node_id TEXT PRIMARY KEY,
    online INTEGER NOT NULL,
    last_seen REAL NOT NULL
);
"""


class Storage:
    def __init__(self, db_path):
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    def close(self):
        with self._lock:
            self._conn.close()

    @staticmethod
    def _now():
        return time.time()

    # ---- 事件 ----
    def log_event(self, kind, node_id, payload=None):
        with self._lock:
            self._conn.execute(
                "INSERT INTO events (ts, kind, node_id, payload) VALUES (?,?,?,?)",
                (self._now(), kind, node_id,
                 json.dumps(payload, ensure_ascii=False) if payload else None))
            self._conn.commit()

    # ---- 在场周期 ----
    def start_occupancy(self, started_at):
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO occupancy_periods (started_at) VALUES (?)", (started_at,))
            self._conn.commit()
            return cur.lastrowid

    def end_occupancy(self, period_id, ended_at):
        with self._lock:
            row = self._conn.execute(
                "SELECT started_at FROM occupancy_periods WHERE id=?", (period_id,)).fetchone()
            if row is None:
                return
            duration = max(0.0, ended_at - row["started_at"])
            self._conn.execute(
                "UPDATE occupancy_periods SET ended_at=?, duration_s=? WHERE id=?",
                (ended_at, duration, period_id))
            self._conn.commit()

    # ---- 设备能耗 ----
    def start_device_usage(self, device, node_id, started_at):
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO device_usage (device, node_id, started_at) VALUES (?,?,?)",
                (device, node_id, started_at))
            self._conn.commit()
            return cur.lastrowid

    def end_device_usage(self, usage_id, ended_at, watts):
        with self._lock:
            row = self._conn.execute(
                "SELECT started_at FROM device_usage WHERE id=?", (usage_id,)).fetchone()
            if row is None:
                return
            duration = max(0.0, ended_at - row["started_at"])
            energy = watts * duration / 3600.0
            self._conn.execute(
                "UPDATE device_usage SET ended_at=?, duration_s=?, watts=?, energy_wh=? WHERE id=?",
                (ended_at, duration, watts, energy, usage_id))
            self._conn.commit()

    # ---- 告警 ----
    def log_alarm(self, alarm_type, message, node_id=None):
        with self._lock:
            self._conn.execute(
                "INSERT INTO alarms (ts, alarm_type, node_id, message) VALUES (?,?,?,?)",
                (self._now(), alarm_type, node_id, message))
            self._conn.commit()

    # ---- 节点状态 ----
    def upsert_node_status(self, node_id, online):
        with self._lock:
            self._conn.execute(
                "INSERT INTO node_status (node_id, online, last_seen) VALUES (?,?,?) "
                "ON CONFLICT(node_id) DO UPDATE SET online=excluded.online, last_seen=excluded.last_seen",
                (node_id, 1 if online else 0, self._now()))
            self._conn.commit()

    def stale_nodes(self, timeout_seconds):
        """仍在线的节点中,超过 timeout 秒未上报的视为离线。"""
        cutoff = self._now() - timeout_seconds
        with self._lock:
            rows = self._conn.execute(
                "SELECT node_id FROM node_status WHERE online=1 AND last_seen < ?",
                (cutoff,)).fetchall()
        return [r["node_id"] for r in rows]

    # ---- 统计 ----
    def usage_rate(self, start_ts, end_ts):
        """窗口内使用率 = 在场时长 / 窗口时长(0~1)。"""
        window = max(1e-6, end_ts - start_ts)
        return min(1.0, self._occupied_seconds(start_ts, end_ts) / window)

    def _occupied_seconds(self, start_ts, end_ts):
        with self._lock:
            rows = self._conn.execute(
                "SELECT started_at, ended_at FROM occupancy_periods "
                "WHERE started_at < ? AND (ended_at IS NULL OR ended_at > ?)",
                (end_ts, start_ts)).fetchall()
        total = 0.0
        for r in rows:
            s = max(start_ts, r["started_at"])
            e = min(end_ts, r["ended_at"]) if r["ended_at"] is not None else end_ts
            total += max(0.0, e - s)
        return total

    def energy_total(self, start_ts, end_ts):
        """窗口内总能耗(瓦时)。"""
        with self._lock:
            row = self._conn.execute(
                "SELECT COALESCE(SUM(energy_wh), 0) AS e FROM device_usage "
                "WHERE started_at < ? AND (ended_at IS NULL OR ended_at > ?)",
                (end_ts, start_ts)).fetchone()
        return row["e"]

    def recent_events(self, limit=50):
        with self._lock:
            rows = self._conn.execute(
                "SELECT ts, kind, node_id, payload FROM events ORDER BY id DESC LIMIT ?",
                (limit,)).fetchall()
        return [dict(r) for r in rows]
