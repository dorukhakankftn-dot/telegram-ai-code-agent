"""
Görev Yöneticisi - Günlük (recurring) ve tek seferlik (one-time) görevler.
Günlük görevler her gün belirtilen saatte çalışır.
Tek seferlik görevler tamamlanınca silinir.
"""
import sqlite3
import json
import time
import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from memory import get_connection

logger = logging.getLogger(__name__)


def init_task_tables():
    """Görev tablolarını oluşturur."""
    conn = get_connection()
    cursor = conn.cursor()

    # Günlük (recurring) görevler
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            schedule_time TEXT NOT NULL,
            action_type TEXT NOT NULL,
            action_params TEXT DEFAULT '{}',
            enabled INTEGER DEFAULT 1,
            last_run REAL DEFAULT 0,
            last_result TEXT DEFAULT '',
            created_at REAL NOT NULL
        )
    """)

    # Tek seferlik görevler
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS onetime_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            priority INTEGER DEFAULT 5,
            action_type TEXT NOT NULL,
            action_params TEXT DEFAULT '{}',
            result TEXT DEFAULT '',
            created_at REAL NOT NULL,
            completed_at REAL DEFAULT 0
        )
    """)

    # Görev çalıştırma geçmişi
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS task_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            task_type TEXT NOT NULL,
            chat_id INTEGER NOT NULL,
            result TEXT NOT NULL,
            success INTEGER DEFAULT 1,
            executed_at REAL NOT NULL
        )
    """)

    conn.commit()
    conn.close()


class DailyTaskManager:
    """Günlük tekrarlayan görevleri yönetir."""

    def __init__(self, chat_id: int):
        self.chat_id = chat_id
        init_task_tables()

    def add_task(self, name: str, description: str, schedule_time: str,
                 action_type: str, action_params: dict = None) -> str:
        """
        Yeni günlük görev ekler.
        schedule_time: "HH:MM" formatında (24 saat)
        action_type: "security_check", "health_check", "custom", vb.
        """
        try:
            conn = get_connection()
            conn.execute(
                """INSERT INTO daily_tasks 
                   (chat_id, name, description, schedule_time, action_type, action_params, enabled, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, 1, ?)""",
                (self.chat_id, name, description, schedule_time,
                 action_type, json.dumps(action_params or {}), time.time())
            )
            conn.commit()
            conn.close()
            return f"✅ Günlük görev eklendi: **{name}**\n⏰ Her gün saat {schedule_time}'de çalışacak."
        except Exception as e:
            return f"❌ Görev ekleme hatası: {str(e)}"

    def remove_task(self, task_id: int) -> str:
        """Günlük görevi siler."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT name FROM daily_tasks WHERE id = ? AND chat_id = ?",
                (task_id, self.chat_id)
            )
            row = cursor.fetchone()
            if not row:
                conn.close()
                return "❌ Görev bulunamadı."

            conn.execute("DELETE FROM daily_tasks WHERE id = ? AND chat_id = ?",
                        (task_id, self.chat_id))
            conn.commit()
            conn.close()
            return f"✅ Günlük görev silindi: **{row['name']}**"
        except Exception as e:
            return f"❌ Silme hatası: {str(e)}"

    def list_tasks(self) -> str:
        """Tüm günlük görevleri listeler."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT * FROM daily_tasks WHERE chat_id = ? ORDER BY schedule_time",
                (self.chat_id,)
            )
            rows = cursor.fetchall()
            conn.close()

            if not rows:
                return "📋 Henüz günlük görev yok.\n\n💡 Eklemek için: 'her gün 09:00'da GitHub repolarımı kontrol et' gibi söyle."

            text = "📋 **Günlük Görevler:**\n\n"
            for row in rows:
                status = "✅" if row["enabled"] else "⏸️"
                last_run = ""
                if row["last_run"] > 0:
                    last_dt = datetime.fromtimestamp(row["last_run"])
                    last_run = f" | Son: {last_dt.strftime('%d/%m %H:%M')}"
                text += f"{status} **#{row['id']}** [{row['schedule_time']}] {row['name']}{last_run}\n"
                text += f"   📝 {row['description'][:80]}\n\n"

            return text
        except Exception as e:
            return f"❌ Listeleme hatası: {str(e)}"

    def toggle_task(self, task_id: int, enabled: bool) -> str:
        """Görevi aktif/pasif yapar."""
        try:
            conn = get_connection()
            conn.execute(
                "UPDATE daily_tasks SET enabled = ? WHERE id = ? AND chat_id = ?",
                (1 if enabled else 0, task_id, self.chat_id)
            )
            conn.commit()
            conn.close()
            status = "aktif ✅" if enabled else "pasif ⏸️"
            return f"Görev #{task_id} artık {status}"
        except Exception as e:
            return f"❌ Hata: {str(e)}"

    def get_due_tasks(self) -> List[Dict]:
        """Çalıştırılması gereken görevleri döndürür."""
        try:
            now = datetime.now()
            current_time = now.strftime("%H:%M")
            today_start = now.replace(hour=0, minute=0, second=0).timestamp()

            conn = get_connection()
            cursor = conn.execute(
                """SELECT * FROM daily_tasks 
                   WHERE chat_id = ? AND enabled = 1 
                   AND schedule_time = ? AND last_run < ?""",
                (self.chat_id, current_time, today_start)
            )
            rows = cursor.fetchall()
            conn.close()

            tasks = []
            for row in rows:
                tasks.append({
                    "id": row["id"],
                    "name": row["name"],
                    "description": row["description"],
                    "action_type": row["action_type"],
                    "action_params": json.loads(row["action_params"]),
                })
            return tasks
        except Exception as e:
            logger.error(f"Due tasks hatası: {e}")
            return []

    def mark_completed(self, task_id: int, result: str):
        """Günlük görevin bugünkü çalışmasını işaretler."""
        try:
            conn = get_connection()
            now = time.time()
            conn.execute(
                "UPDATE daily_tasks SET last_run = ?, last_result = ? WHERE id = ?",
                (now, result[:500], task_id)
            )
            conn.execute(
                "INSERT INTO task_history (task_id, task_type, chat_id, result, success, executed_at) VALUES (?, 'daily', ?, ?, 1, ?)",
                (task_id, self.chat_id, result[:500], now)
            )
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"Mark completed hatası: {e}")


class OneTimeTaskManager:
    """Tek seferlik görevleri yönetir."""

    def __init__(self, chat_id: int):
        self.chat_id = chat_id
        init_task_tables()

    def add_task(self, name: str, description: str, action_type: str = "custom",
                 action_params: dict = None, priority: int = 5) -> str:
        """Yeni tek seferlik görev ekler."""
        try:
            conn = get_connection()
            conn.execute(
                """INSERT INTO onetime_tasks 
                   (chat_id, name, description, status, priority, action_type, action_params, created_at)
                   VALUES (?, ?, ?, 'pending', ?, ?, ?, ?)""",
                (self.chat_id, name, description, priority,
                 action_type, json.dumps(action_params or {}), time.time())
            )
            conn.commit()
            conn.close()
            return f"✅ Görev eklendi: **{name}**\n📋 Durum: Beklemede"
        except Exception as e:
            return f"❌ Görev ekleme hatası: {str(e)}"

    def complete_task(self, task_id: int, result: str) -> str:
        """Görevi tamamlandı olarak işaretler ve siler."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT name FROM onetime_tasks WHERE id = ? AND chat_id = ?",
                (task_id, self.chat_id)
            )
            row = cursor.fetchone()
            if not row:
                conn.close()
                return "❌ Görev bulunamadı."

            # Geçmişe kaydet
            conn.execute(
                "INSERT INTO task_history (task_id, task_type, chat_id, result, success, executed_at) VALUES (?, 'onetime', ?, ?, 1, ?)",
                (task_id, self.chat_id, result[:500], time.time())
            )
            # Görevi sil
            conn.execute("DELETE FROM onetime_tasks WHERE id = ?", (task_id,))
            conn.commit()
            conn.close()
            return f"✅ Görev tamamlandı ve silindi: **{row['name']}**"
        except Exception as e:
            return f"❌ Hata: {str(e)}"

    def list_tasks(self) -> str:
        """Bekleyen tek seferlik görevleri listeler."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT * FROM onetime_tasks WHERE chat_id = ? AND status = 'pending' ORDER BY priority DESC, created_at",
                (self.chat_id,)
            )
            rows = cursor.fetchall()
            conn.close()

            if not rows:
                return "📋 Bekleyen tek seferlik görev yok."

            text = "📋 **Tek Seferlik Görevler:**\n\n"
            for row in rows:
                priority_emoji = "🔴" if row["priority"] >= 8 else "🟡" if row["priority"] >= 5 else "🟢"
                text += f"{priority_emoji} **#{row['id']}** {row['name']}\n"
                text += f"   📝 {row['description'][:100]}\n\n"

            return text
        except Exception as e:
            return f"❌ Listeleme hatası: {str(e)}"

    def remove_task(self, task_id: int) -> str:
        """Tek seferlik görevi siler."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT name FROM onetime_tasks WHERE id = ? AND chat_id = ?",
                (task_id, self.chat_id)
            )
            row = cursor.fetchone()
            if not row:
                conn.close()
                return "❌ Görev bulunamadı."

            conn.execute("DELETE FROM onetime_tasks WHERE id = ? AND chat_id = ?",
                        (task_id, self.chat_id))
            conn.commit()
            conn.close()
            return f"✅ Görev silindi: **{row['name']}**"
        except Exception as e:
            return f"❌ Silme hatası: {str(e)}"

    def update_status(self, task_id: int, status: str):
        """Görev durumunu günceller."""
        try:
            conn = get_connection()
            conn.execute(
                "UPDATE onetime_tasks SET status = ? WHERE id = ? AND chat_id = ?",
                (status, task_id, self.chat_id)
            )
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"Status update hatası: {e}")


class ProjectManager:
    """Proje bazlı dosya ve görev yönetimi."""

    def __init__(self, chat_id: int):
        self.chat_id = chat_id
        self._init_project_table()

    def _init_project_table(self):
        """Proje tablosunu oluşturur."""
        conn = get_connection()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                status TEXT DEFAULT 'active',
                metadata TEXT DEFAULT '{}',
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL,
                UNIQUE(chat_id, name)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS project_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                note_type TEXT DEFAULT 'general',
                content TEXT NOT NULL,
                created_at REAL NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS project_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                key_name TEXT NOT NULL,
                key_type TEXT NOT NULL,
                encrypted_value TEXT NOT NULL,
                created_at REAL NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id)
            )
        """)
        conn.commit()
        conn.close()

    def create_project(self, name: str, description: str = "") -> str:
        """Yeni proje oluşturur."""
        try:
            conn = get_connection()
            now = time.time()
            conn.execute(
                "INSERT INTO projects (chat_id, name, description, status, created_at, updated_at) VALUES (?, ?, ?, 'active', ?, ?)",
                (self.chat_id, name, description, now, now)
            )
            conn.commit()
            conn.close()
            return f"✅ Proje oluşturuldu: **{name}**\n📝 {description}" if description else f"✅ Proje oluşturuldu: **{name}**"
        except sqlite3.IntegrityError:
            return f"⚠️ '{name}' adında bir proje zaten var."
        except Exception as e:
            return f"❌ Proje oluşturma hatası: {str(e)}"

    def delete_project(self, name: str) -> str:
        """Projeyi siler (notlarıyla birlikte)."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT id FROM projects WHERE chat_id = ? AND name = ?",
                (self.chat_id, name)
            )
            row = cursor.fetchone()
            if not row:
                conn.close()
                return f"❌ '{name}' adında proje bulunamadı."

            conn.execute("DELETE FROM project_notes WHERE project_id = ?", (row["id"],))
            conn.execute("DELETE FROM projects WHERE id = ?", (row["id"],))
            conn.commit()
            conn.close()
            return f"✅ Proje silindi: **{name}** (tüm notlarıyla birlikte)"
        except Exception as e:
            return f"❌ Silme hatası: {str(e)}"

    def list_projects(self) -> str:
        """Tüm projeleri listeler."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT * FROM projects WHERE chat_id = ? ORDER BY updated_at DESC",
                (self.chat_id,)
            )
            rows = cursor.fetchall()
            conn.close()

            if not rows:
                return "📂 Henüz proje yok.\n\n💡 'X projesine başlıyoruz' diyerek yeni proje oluşturabilirsin."

            text = "📂 **Projeler:**\n\n"
            for row in rows:
                status_emoji = "🟢" if row["status"] == "active" else "⏸️"
                text += f"{status_emoji} **{row['name']}**"
                if row["description"]:
                    text += f" - {row['description'][:60]}"
                text += "\n"

            return text
        except Exception as e:
            return f"❌ Listeleme hatası: {str(e)}"

    def add_note(self, project_name: str, content: str, note_type: str = "general") -> str:
        """Projeye not ekler."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT id FROM projects WHERE chat_id = ? AND name = ?",
                (self.chat_id, project_name)
            )
            row = cursor.fetchone()
            if not row:
                conn.close()
                return f"❌ '{project_name}' projesi bulunamadı."

            conn.execute(
                "INSERT INTO project_notes (project_id, note_type, content, created_at) VALUES (?, ?, ?, ?)",
                (row["id"], note_type, content, time.time())
            )
            conn.execute(
                "UPDATE projects SET updated_at = ? WHERE id = ?",
                (time.time(), row["id"])
            )
            conn.commit()
            conn.close()
            return f"✅ Not eklendi: **{project_name}**"
        except Exception as e:
            return f"❌ Not ekleme hatası: {str(e)}"

    def get_project_context(self, project_name: str) -> str:
        """Proje bağlamını döndürür (LLM context için)."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT id, description FROM projects WHERE chat_id = ? AND name = ?",
                (self.chat_id, project_name)
            )
            row = cursor.fetchone()
            if not row:
                conn.close()
                return ""

            cursor = conn.execute(
                "SELECT note_type, content FROM project_notes WHERE project_id = ? ORDER BY created_at DESC LIMIT 20",
                (row["id"],)
            )
            notes = cursor.fetchall()
            conn.close()

            context = f"📂 Aktif Proje: {project_name}\n"
            if row["description"]:
                context += f"📝 Açıklama: {row['description']}\n"
            if notes:
                context += "\n📋 Proje Notları:\n"
                for note in notes:
                    context += f"  [{note['note_type']}] {note['content'][:200]}\n"

            return context
        except Exception as e:
            logger.error(f"Project context hatası: {e}")
            return ""

    def add_key(self, project_name: str, key_name: str, key_value: str, key_type: str = "generic") -> str:
        """Projeye key ekler (Fernet ile şifrelenerek)."""
        try:
            from security import _get_fernet
            conn = get_connection()
            cursor = conn.execute(
                "SELECT id FROM projects WHERE chat_id = ? AND name = ?",
                (self.chat_id, project_name)
            )
            row = cursor.fetchone()
            if not row:
                conn.close()
                return f"❌ '{project_name}' projesi bulunamadı."

            fernet = _get_fernet()
            encrypted = fernet.encrypt(key_value.encode()).decode()

            conn.execute(
                "INSERT INTO project_keys (project_id, chat_id, key_name, key_type, encrypted_value, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (row["id"], self.chat_id, key_name, key_type, encrypted, time.time())
            )
            conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (time.time(), row["id"]))
            conn.commit()
            conn.close()
            return f"✅ Key eklendi: **{key_name}** ({key_type}) → Proje: **{project_name}**"
        except Exception as e:
            return f"❌ Key ekleme hatası: {str(e)}"

    def get_project_keys(self, project_name: str) -> str:
        """Projedeki key'leri listeler (değerleri göstermez)."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT id FROM projects WHERE chat_id = ? AND name = ?",
                (self.chat_id, project_name)
            )
            row = cursor.fetchone()
            if not row:
                conn.close()
                return f"❌ '{project_name}' projesi bulunamadı."

            cursor = conn.execute(
                "SELECT key_name, key_type, created_at FROM project_keys WHERE project_id = ? ORDER BY created_at DESC",
                (row["id"],)
            )
            keys = cursor.fetchall()
            conn.close()

            if not keys:
                return f"🔐 **{project_name}** projesinde kayıtlı key yok."

            text = f"🔐 **{project_name}** Proje Key'leri:\n\n"
            for k in keys:
                text += f"  • `{k['key_name']}` ({k['key_type']})\n"
            return text
        except Exception as e:
            return f"❌ Hata: {str(e)}"

    def decrypt_project_key(self, project_name: str, key_name: str) -> str:
        """Projedeki bir key'in değerini çözer (dahili kullanım)."""
        try:
            from security import _get_fernet
            conn = get_connection()
            cursor = conn.execute(
                "SELECT id FROM projects WHERE chat_id = ? AND name = ?",
                (self.chat_id, project_name)
            )
            row = cursor.fetchone()
            if not row:
                conn.close()
                return ""

            cursor = conn.execute(
                "SELECT encrypted_value FROM project_keys WHERE project_id = ? AND key_name = ?",
                (row["id"], key_name)
            )
            key_row = cursor.fetchone()
            conn.close()

            if not key_row:
                return ""

            fernet = _get_fernet()
            return fernet.decrypt(key_row["encrypted_value"].encode()).decode()
        except Exception as e:
            logger.error(f"Key decrypt hatası: {e}")
            return ""

    def delete_project_key(self, project_name: str, key_name: str) -> str:
        """Projeden key siler."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT id FROM projects WHERE chat_id = ? AND name = ?",
                (self.chat_id, project_name)
            )
            row = cursor.fetchone()
            if not row:
                conn.close()
                return f"❌ '{project_name}' projesi bulunamadı."

            conn.execute(
                "DELETE FROM project_keys WHERE project_id = ? AND key_name = ?",
                (row["id"], key_name)
            )
            conn.commit()
            conn.close()
            return f"✅ Key silindi: **{key_name}** ← Proje: **{project_name}**"
        except Exception as e:
            return f"❌ Silme hatası: {str(e)}"

    def set_active_project(self, name: str) -> str:
        """Aktif projeyi ayarlar."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT id FROM projects WHERE chat_id = ? AND name = ?",
                (self.chat_id, name)
            )
            if not cursor.fetchone():
                conn.close()
                # Proje yoksa oluştur
                return self.create_project(name)
            conn.close()
            return f"✅ Aktif proje: **{name}**"
        except Exception as e:
            return f"❌ Hata: {str(e)}"
