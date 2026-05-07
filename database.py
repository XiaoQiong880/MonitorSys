"""
数据库模块：SQLite 初始化、users/alerts 表 CRUD 操作
"""

import sqlite3
from datetime import datetime
import config
from utils import hash_password


def get_conn():
    """获取数据库连接"""
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """初始化数据库：建表 + 插入默认 admin 账户"""
    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin','guard')),
            is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scene TEXT NOT NULL CHECK(scene IN ('教学区','停车场')),
            object_class TEXT NOT NULL,
            confidence REAL,
            timestamp TEXT DEFAULT (datetime('now','localtime')),
            status TEXT DEFAULT '未处理' CHECK(status IN ('未处理','已处理')),
            handler_id INTEGER,
            remark TEXT,
            image_path TEXT,
            video_clip_path TEXT,
            FOREIGN KEY (handler_id) REFERENCES users(id)
        )
    """)

    # 插入默认管理员（如果不存在）
    existing = cursor.execute(
        "SELECT id FROM users WHERE username = ?",
        (config.DEFAULT_ADMIN_USERNAME,)
    ).fetchone()

    if not existing:
        pw_hash = hash_password(config.DEFAULT_ADMIN_PASSWORD)
        cursor.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'admin')",
            (config.DEFAULT_ADMIN_USERNAME, pw_hash)
        )

    conn.commit()
    conn.close()


# ==================== 用户相关 ====================

def authenticate(username, password):
    """验证用户登录，成功返回用户记录，失败返回 None"""
    from utils import verify_password
    conn = get_conn()
    user = conn.execute(
        "SELECT * FROM users WHERE username = ? AND is_active = 1",
        (username,)
    ).fetchone()
    conn.close()
    if user and verify_password(password, user["password_hash"]):
        return dict(user)
    return None


def get_guards():
    """获取所有安保员列表"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, username, is_active, created_at FROM users WHERE role = 'guard' ORDER BY id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_guard(username, password):
    """创建安保员账户，返回 (success, message)"""
    conn = get_conn()
    try:
        pw_hash = hash_password(password)
        conn.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'guard')",
            (username, pw_hash)
        )
        conn.commit()
        return True, "安保员创建成功"
    except sqlite3.IntegrityError:
        return False, "用户名已存在"
    finally:
        conn.close()


def set_guard_active(guard_id, active):
    """启用/禁用安保员"""
    conn = get_conn()
    conn.execute("UPDATE users SET is_active = ? WHERE id = ? AND role = 'guard'",
                 (1 if active else 0, guard_id))
    conn.commit()
    conn.close()


def delete_guard(guard_id):
    """删除安保员"""
    conn = get_conn()
    conn.execute("DELETE FROM users WHERE id = ? AND role = 'guard'", (guard_id,))
    conn.commit()
    conn.close()


# ==================== 报警相关 ====================

def insert_alert(scene, object_class, confidence, image_path=None):
    """插入报警记录"""
    conn = get_conn()
    cursor = conn.execute(
        "INSERT INTO alerts (scene, object_class, confidence, image_path) VALUES (?, ?, ?, ?)",
        (scene, object_class, confidence, image_path)
    )
    alert_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return alert_id


def get_alerts(scene=None, status=None, start_time=None, end_time=None):
    """按条件查询报警记录"""
    conn = get_conn()
    conditions = []
    params = []

    if scene:
        conditions.append("scene = ?")
        params.append(scene)
    if status:
        conditions.append("status = ?")
        params.append(status)
    if start_time:
        conditions.append("timestamp >= ?")
        params.append(start_time)
    if end_time:
        conditions.append("timestamp <= ?")
        params.append(end_time)

    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    sql = f"SELECT * FROM alerts{where} ORDER BY timestamp DESC"

    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_recent_alerts(limit=50):
    """获取最近的报警记录"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM alerts ORDER BY timestamp DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def handle_alert(alert_id, handler_id, remark):
    """处理报警：更新状态、处理人、备注"""
    conn = get_conn()
    conn.execute(
        "UPDATE alerts SET status='已处理', handler_id=?, remark=? WHERE id=?",
        (handler_id, remark, alert_id)
    )
    conn.commit()
    conn.close()


def get_alert_stats(days=7):
    """获取近N天每日各场景报警统计"""
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT date(timestamp) as day, scene, COUNT(*) as cnt
        FROM alerts
        WHERE timestamp >= datetime('now', 'localtime', ?)
        GROUP BY day, scene
        ORDER BY day
        """,
        (f"-{days} days",)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
