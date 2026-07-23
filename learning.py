"""
Self-Learning (Kendini Geliştirme) modülü.
Bot her etkileşimden öğrenir, hatalarını kaydeder ve bir dahaki sefere düzeltir.
"""
import sqlite3
import json
import time
import logging
from typing import List, Dict, Optional
from memory import get_connection

logger = logging.getLogger(__name__)


def init_learning_tables():
    """Öğrenme tablolarını oluşturur."""
    conn = get_connection()
    cursor = conn.cursor()

    # Öğrenilen kurallar tablosu
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS learned_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            rule TEXT NOT NULL,
            context TEXT DEFAULT '',
            confidence REAL DEFAULT 1.0,
            usage_count INTEGER DEFAULT 0,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        )
    """)

    # Hata geçmişi tablosu
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS error_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            user_input TEXT NOT NULL,
            bot_action TEXT NOT NULL,
            error_type TEXT NOT NULL,
            correction TEXT NOT NULL,
            lesson TEXT NOT NULL,
            timestamp REAL NOT NULL
        )
    """)

    # Kullanıcı tercihleri tablosu
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_preferences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            preference_key TEXT NOT NULL,
            preference_value TEXT NOT NULL,
            learned_from TEXT DEFAULT '',
            updated_at REAL NOT NULL,
            UNIQUE(chat_id, preference_key)
        )
    """)

    # Başarılı pattern'ler tablosu
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS successful_patterns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trigger_pattern TEXT NOT NULL,
            action_taken TEXT NOT NULL,
            tool_used TEXT DEFAULT '',
            success_count INTEGER DEFAULT 1,
            last_used REAL NOT NULL
        )
    """)

    conn.commit()
    conn.close()


class SelfLearning:
    """
    Kendini geliştiren öğrenme sistemi.
    Her etkileşimden ders çıkarır ve gelecekte daha iyi performans gösterir.
    """

    def __init__(self, chat_id: int):
        self.chat_id = chat_id
        init_learning_tables()

    # ==================== KURAL YÖNETİMİ ====================

    def add_rule(self, category: str, rule: str, context: str = "") -> bool:
        """Yeni bir öğrenilmiş kural ekler."""
        try:
            conn = get_connection()
            now = time.time()

            # Aynı kural zaten var mı kontrol et
            cursor = conn.execute(
                "SELECT id, confidence, usage_count FROM learned_rules WHERE rule = ?",
                (rule,)
            )
            existing = cursor.fetchone()

            if existing:
                # Kuralın güvenilirliğini artır
                conn.execute(
                    "UPDATE learned_rules SET confidence = MIN(confidence + 0.1, 1.0), usage_count = usage_count + 1, updated_at = ? WHERE id = ?",
                    (now, existing["id"])
                )
            else:
                conn.execute(
                    "INSERT INTO learned_rules (category, rule, context, confidence, usage_count, created_at, updated_at) VALUES (?, ?, ?, 1.0, 0, ?, ?)",
                    (category, rule, context, now, now)
                )

            conn.commit()
            conn.close()
            logger.info(f"Kural öğrenildi [{category}]: {rule}")
            return True

        except Exception as e:
            logger.error(f"Kural ekleme hatası: {e}")
            return False

    def get_relevant_rules(self, user_input: str, limit: int = 10) -> List[str]:
        """Kullanıcı girdisiyle ilgili kuralları döndürür."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT rule, category, confidence FROM learned_rules WHERE confidence >= 0.5 ORDER BY confidence DESC, usage_count DESC LIMIT ?",
                (limit,)
            )
            rows = cursor.fetchall()
            conn.close()

            rules = [row["rule"] for row in rows]
            return rules

        except Exception as e:
            logger.error(f"Kural getirme hatası: {e}")
            return []

    # ==================== HATA KAYDI ====================

    def log_error(self, user_input: str, bot_action: str, error_type: str, correction: str, lesson: str):
        """Bir hatayı ve ondan çıkarılan dersi kaydeder."""
        try:
            conn = get_connection()
            conn.execute(
                "INSERT INTO error_log (chat_id, user_input, bot_action, error_type, correction, lesson, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (self.chat_id, user_input, bot_action, error_type, correction, lesson, time.time())
            )
            conn.commit()
            conn.close()

            # Dersi otomatik olarak kural haline getir
            self.add_rule(
                category="error_correction",
                rule=lesson,
                context=f"Hata: {error_type} | Girdi: {user_input[:100]}"
            )

            logger.info(f"Hata kaydedildi ve ders çıkarıldı: {lesson}")

        except Exception as e:
            logger.error(f"Hata kaydetme hatası: {e}")

    # ==================== KULLANICI TERCİHLERİ ====================

    def learn_preference(self, key: str, value: str, learned_from: str = ""):
        """Kullanıcı tercihini öğrenir ve kaydeder."""
        try:
            conn = get_connection()
            now = time.time()
            conn.execute(
                """INSERT INTO user_preferences (chat_id, preference_key, preference_value, learned_from, updated_at)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(chat_id, preference_key) DO UPDATE SET
                   preference_value = excluded.preference_value,
                   learned_from = excluded.learned_from,
                   updated_at = excluded.updated_at""",
                (self.chat_id, key, value, learned_from, now)
            )
            conn.commit()
            conn.close()
            logger.info(f"Tercih öğrenildi: {key} = {value}")

        except Exception as e:
            logger.error(f"Tercih kaydetme hatası: {e}")

    def get_preferences(self) -> Dict[str, str]:
        """Kullanıcının tüm tercihlerini döndürür."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT preference_key, preference_value FROM user_preferences WHERE chat_id = ?",
                (self.chat_id,)
            )
            rows = cursor.fetchall()
            conn.close()
            return {row["preference_key"]: row["preference_value"] for row in rows}

        except Exception as e:
            logger.error(f"Tercih getirme hatası: {e}")
            return {}

    # ==================== BAŞARILI PATTERN'LER ====================

    def record_success(self, trigger: str, action: str, tool: str = ""):
        """Başarılı bir etkileşim pattern'ini kaydeder."""
        try:
            conn = get_connection()
            now = time.time()

            cursor = conn.execute(
                "SELECT id, success_count FROM successful_patterns WHERE trigger_pattern = ? AND action_taken = ?",
                (trigger, action)
            )
            existing = cursor.fetchone()

            if existing:
                conn.execute(
                    "UPDATE successful_patterns SET success_count = success_count + 1, last_used = ? WHERE id = ?",
                    (now, existing["id"])
                )
            else:
                conn.execute(
                    "INSERT INTO successful_patterns (trigger_pattern, action_taken, tool_used, success_count, last_used) VALUES (?, ?, ?, 1, ?)",
                    (trigger, action, tool, now)
                )

            conn.commit()
            conn.close()

        except Exception as e:
            logger.error(f"Başarı kaydetme hatası: {e}")

    # ==================== CONTEXT OLUŞTURMA ====================

    def build_learning_context(self, user_input: str) -> str:
        """
        Öğrenilmiş bilgilerden LLM'e eklenecek context oluşturur.
        Bu context, botun geçmiş deneyimlerinden faydalanmasını sağlar.
        """
        context_parts = []

        # 1. İlgili kurallar
        rules = self.get_relevant_rules(user_input)
        if rules:
            context_parts.append("📚 ÖĞRENİLMİŞ KURALLAR (bunlara mutlaka uy):")
            for i, rule in enumerate(rules, 1):
                context_parts.append(f"  {i}. {rule}")

        # 2. Kullanıcı tercihleri
        prefs = self.get_preferences()
        if prefs:
            context_parts.append("\n👤 KULLANICI TERCİHLERİ:")
            for key, value in prefs.items():
                context_parts.append(f"  • {key}: {value}")

        # 3. Son hatalardan dersler
        recent_lessons = self._get_recent_lessons(limit=5)
        if recent_lessons:
            context_parts.append("\n⚠️ GEÇMİŞ HATALARDAN DERSLER (tekrarlama!):")
            for lesson in recent_lessons:
                context_parts.append(f"  • {lesson}")

        if context_parts:
            return "\n".join(context_parts)
        return ""

    def _get_recent_lessons(self, limit: int = 5) -> List[str]:
        """Son hatalardan çıkarılan dersleri döndürür."""
        try:
            conn = get_connection()
            cursor = conn.execute(
                "SELECT DISTINCT lesson FROM error_log WHERE chat_id = ? ORDER BY timestamp DESC LIMIT ?",
                (self.chat_id, limit)
            )
            rows = cursor.fetchall()
            conn.close()
            return [row["lesson"] for row in rows]

        except Exception as e:
            logger.error(f"Ders getirme hatası: {e}")
            return []

    # ==================== OTOMATİK ÖĞRENME ====================

    def analyze_interaction(self, user_input: str, bot_response: str, tool_used: str = "", success: bool = True):
        """
        Her etkileşimi analiz eder ve otomatik öğrenme yapar.
        """
        if success and tool_used:
            # Başarılı araç kullanımını kaydet
            trigger = self._extract_trigger(user_input)
            self.record_success(trigger, bot_response[:100], tool_used)

        # Kullanıcı dilini/tarzını öğren
        if any(word in user_input.lower() for word in ["türkçe", "turkish"]):
            self.learn_preference("language", "turkish", user_input[:50])

        # Repo isimlendirme tercihini öğren
        if "repo" in user_input.lower():
            if "-" in user_input:
                self.learn_preference("repo_naming", "kebab-case", user_input[:50])
            elif "_" in user_input:
                self.learn_preference("repo_naming", "snake_case", user_input[:50])

    def learn_from_correction(self, original_input: str, correction_input: str):
        """
        Kullanıcı bir düzeltme yaptığında (örn: "hayır, şöyle yap") otomatik öğrenir.
        """
        correction_keywords = ["hayır", "yanlış", "düzelt", "öyle değil", "tekrar", "değiştir"]

        if any(kw in correction_input.lower() for kw in correction_keywords):
            lesson = f"Kullanıcı '{original_input[:50]}' dediğinde, '{correction_input[:100]}' şeklinde düzeltme yaptı. Bir dahaki sefere düzeltilmiş versiyonu uygula."
            self.log_error(
                user_input=original_input,
                bot_action="Yanlış aksiyon alındı",
                error_type="user_correction",
                correction=correction_input,
                lesson=lesson
            )

    @staticmethod
    def _extract_trigger(text: str) -> str:
        """Metinden tetikleyici pattern çıkarır."""
        # İlk 50 karakteri veya ilk cümleyi al
        text = text.strip()
        if "." in text[:80]:
            return text[:text.index(".") + 1]
        return text[:50]


# ==================== DEFAULT KURALLAR ====================

def install_default_rules():
    """Başlangıç kurallarını yükler (ilk çalıştırmada)."""
    # Önce tabloların var olduğundan emin ol
    init_learning_tables()

    conn = get_connection()
    try:
        cursor = conn.execute("SELECT COUNT(*) as cnt FROM learned_rules")
        count = cursor.fetchone()["cnt"]
    except Exception:
        count = 0
    finally:
        conn.close()

    if count > 0:
        return  # Zaten kurallar var

    default_rules = [
        ("naming", "Repo adlarında Türkçe karakter (ç, ğ, ı, ö, ş, ü) kullanma. Otomatik olarak Latin karşılıklarına çevir."),
        ("naming", "Repo adlarında boşluk kullanma. Boşlukları tire (-) ile değiştir."),
        ("behavior", "Kullanıcıya asla 'şu kodu çalıştırın' veya 'şu adımları izleyin' deme. İşi kendin yap."),
        ("behavior", "Kullanıcı bir işlem istediğinde, önce işlemi yap, sonra sonucu bildir."),
        ("behavior", "Kullanıcı 'bütün repoları private yap' derse github_set_all_repos_private aracını kullan, tek tek yapma."),
        ("behavior", "Kullanıcı düzeltme istediğinde (hayır, yanlış, düzelt gibi) hemen düzelt, tekrar açıklama yapma."),
        ("communication", "Yanıtları kısa ve öz tut. Gereksiz açıklama yapma."),
        ("communication", "İşlem başarılıysa kısa bir onay ver. Başarısızsa nedenini ve alternatifi söyle."),
        ("security", "API key, token veya şifre içeren mesajları otomatik algıla ve sansürle."),
        ("github", "Repo oluşturulurken kullanıcının verdiği adı GitHub uyumlu formata çevir ama anlamını koru."),
    ]

    learner = SelfLearning(chat_id=0)  # Global kurallar
    for category, rule in default_rules:
        learner.add_rule(category, rule)

    logger.info(f"✅ {len(default_rules)} varsayılan kural yüklendi.")
