"""存储模块 - SQLite快照存储与历史查询"""

import os
import sqlite3
import logging
from typing import Optional, List
from datetime import datetime

logger = logging.getLogger(__name__)


class Storage:
    """SQLite存储,管理页面快照历史"""

    def __init__(self, db_path: str):
        """初始化存储,自动创建目录与表

        :param db_path: SQLite数据库文件路径
        """
        self.db_path = db_path
        # 确保目录存在
        db_dir = os.path.dirname(db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """创建表结构(若不存在)"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL,
                    university_name TEXT,
                    content_hash TEXT NOT NULL,
                    content TEXT,
                    fetched_at TEXT NOT NULL
                )
            """)
            # 为查询性能创建索引
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_url_time "
                "ON snapshots(url, fetched_at DESC)"
            )
            conn.commit()

    def get_last_hash(self, url: str) -> Optional[str]:
        """获取某URL最近一次快照的哈希

        :param url: 目标URL
        :return: 最近哈希,无历史返回None
        """
        with sqlite3.connect(self.db_path) as conn:
            # 按 id 倒序(自增主键,比时间戳更可靠,避免同秒插入排序不稳)
            row = conn.execute(
                "SELECT content_hash FROM snapshots "
                "WHERE url = ? ORDER BY id DESC LIMIT 1",
                (url,),
            ).fetchone()
        return row[0] if row else None

    def save_snapshot(self, url: str, university_name: str,
                      content_hash: str, content: str) -> None:
        """保存一次快照

        :param url: 目标URL
        :param university_name: 院校名称
        :param content_hash: 内容哈希
        :param content: 正文文本
        """
        fetched_at = datetime.now().isoformat(timespec="seconds")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO snapshots "
                "(url, university_name, content_hash, content, fetched_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (url, university_name, content_hash, content, fetched_at),
            )
            conn.commit()

    def get_last_content(self, url: str) -> Optional[str]:
        """获取某URL最近一次快照的正文内容(用于差分对比)

        :param url: 目标URL
        :return: 最近正文,无历史返回None
        """
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT content FROM snapshots "
                "WHERE url = ? ORDER BY id DESC LIMIT 1",
                (url,),
            ).fetchone()
        return row[0] if row else None

    def get_history(self, url: str, limit: int = 10) -> List[dict]:
        """获取某URL的历史快照列表

        :param url: 目标URL
        :param limit: 返回条数
        :return: 快照记录列表(按时间倒序)
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM snapshots WHERE url = ? "
                "ORDER BY id DESC LIMIT ?",
                (url, limit),
            ).fetchall()
        return [dict(r) for r in rows]
