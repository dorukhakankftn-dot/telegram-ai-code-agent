"""
Hafıza ve Checkpoint modülü - SQLite tabanlı kalıcı bellek yönetimi.
Render sunucusu yeniden başlasa bile konuşma geçmişi ve görev durumları korunur.
"""
import sqlite3
import json
import os
import time
from typing import List, Dict, Optional
from config import DATABASE_PATH


def _ensure_db_dir():
    """Veritabanı dizininin var olduğundan emin ol."""
    db_dir = os.path.dirname(DATABASE_PATH)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    """Thread-safe SQLite bağlantısı döndürür."""
    _ensure_db_dir()
    conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_database():
    """Veritabanı tablolarını oluşturur."""
    conn = get_connection()
    cursor = conn.cursor()

    # Konuşma geçmişi tablosu
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            timestamp REAL NOT NULL,
            metadata TEXT DEFAULT '{}'
        )
    """)

    # Görev durumları tablosu (Checkpoint)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            task_id TEXT UNIQUE NOT NULL,
            description TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            steps TEXT DEFAULT '[]',
            current_step INTEGER DEFAULT 0,
            result TEXT DEFAULT '',
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        )
    """)

    # Kullanıcı ayarları tablosu
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_settings (
            chat_id INTEGER PRIMARY KEY,
            settings TEXT DEFAULT '{}',
            updated_at REAL NOT NULL
        )
    """)

    conn.commit()
    conn.close()


class ConversationMemory:
    """Konuşma geçmişi yönetimi."""

    def __init__(self, chat_id: int, max_history: int = 20):
        self.chat_id = chat_id
        self.max_history = max_history

    def add_message(self, role: str, content: str, metadata: dict = None):
        """Yeni mesaj ekler."""
        conn = get_connection()
        conn.execute(
            "INSERT INTO conversations (chat_id, role, content, timestamp, metadata) VALUES (?, ?, ?, ?, ?)",
            (self.chat_id, role, content, time.time(), json.dumps(metadata or {}))
        )
        conn.commit()
        conn.close()

    def get_history(self, limit: int = None) -> List[Dict]:
        """Konuşma geçmişini döndürür."""
        limit = limit or self.max_history
        conn = get_connection()
        cursor = conn.execute(
            "SELECT role, content, timestamp FROM conversations WHERE chat_id = ? ORDER BY timestamp DESC LIMIT ?",
            (self.chat_id, limit)
        )
        rows = cursor.fetchall()
        conn.close()

        messages = [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]
        return messages

    def clear_history(self):
        """Konuşma geçmişini temizler."""
        conn = get_connection()
        conn.execute("DELETE FROM conversations WHERE chat_id = ?", (self.chat_id,))
        conn.commit()
        conn.close()


class TaskCheckpoint:
    """Görev checkpoint yönetimi - Yarım kalan görevleri devam ettirir."""

    def __init__(self, chat_id: int):
        self.chat_id = chat_id

    def create_task(self, task_id: str, description: str, steps: List[str]) -> dict:
        """Yeni görev oluşturur."""
        now = time.time()
        conn = get_connection()
        conn.execute(
            """INSERT OR REPLACE INTO tasks 
               (chat_id, task_id, description, status, steps, current_step, result, created_at, updated_at) 
               VALUES (?, ?, ?, 'in_progress', ?, 0, '', ?, ?)""",
            (self.chat_id, task_id, description, json.dumps(steps), now, now)
        )
        conn.commit()
        conn.close()
        return {"task_id": task_id, "description": description, "steps": steps, "status": "in_progress"}

    def update_step(self, task_id: str, step_index: int, result: str = ""):
        """Görev adımını günceller."""
        conn = get_connection()
        conn.execute(
            "UPDATE tasks SET current_step = ?, result = ?, updated_at = ? WHERE task_id = ?",
            (step_index, result, time.time(), task_id)
        )
        conn.commit()
        conn.close()

    def complete_task(self, task_id: str, result: str):
        """Görevi tamamlandı olarak işaretler."""
        conn = get_connection()
        conn.execute(
            "UPDATE tasks SET status = 'completed', result = ?, updated_at = ? WHERE task_id = ?",
            (result, time.time(), task_id)
        )
        conn.commit()
        conn.close()

    def get_pending_tasks(self) -> List[Dict]:
        """Tamamlanmamış görevleri döndürür."""
        conn = get_connection()
        cursor = conn.execute(
            "SELECT * FROM tasks WHERE chat_id = ? AND status = 'in_progress' ORDER BY created_at DESC",
            (self.chat_id,)
        )
        rows = cursor.fetchall()
        conn.close()

        tasks = []
        for row in rows:
            tasks.append({
                "task_id": row["task_id"],
                "description": row["description"],
                "steps": json.loads(row["steps"]),
                "current_step": row["current_step"],
                "status": row["status"],
                "result": row["result"]
            })
        return tasks

    def get_task(self, task_id: str) -> Optional[Dict]:
        """Belirli bir görevi döndürür."""
        conn = get_connection()
        cursor = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,))
        row = cursor.fetchone()
        conn.close()

        if row:
            return {
                "task_id": row["task_id"],
                "description": row["description"],
                "steps": json.loads(row["steps"]),
                "current_step": row["current_step"],
                "status": row["status"],
                "result": row["result"]
            }
        return None
