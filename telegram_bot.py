"""
Telegram Bot modülü - Mesaj işleme, typing durumu ve komut yönetimi.
"""
import asyncio
import logging
import re
from telegram import Update, Bot
from telegram.constants import ChatAction, ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)
from memory import ConversationMemory, TaskCheckpoint
from llm_manager import llm
from security import detect_secret, encrypt_secret, censor_message, list_secrets
from tools import github_tool, web_tool, file_tool, code_tool
from config import TELEGRAM_BOT_TOKEN

logger = logging.getLogger(__name__)


# ==================== TYPING INDICATOR ====================

class TypingIndicator:
    """
    Sürekli 'yazıyor...' durumunu aktif tutan yardımcı sınıf.
    Bot işlem yaparken kullanıcı 'yazıyor...' görür.
    """

    def __init__(self, bot: Bot, chat_id: int):
        self.bot = bot
        self.chat_id = chat_id
        self._task: asyncio.Task = None
        self._running = False

    async def start(self):
        """Typing indicator'ı başlatır."""
        self._running = True
        self._task = asyncio.create_task(self._keep_typing())

    async def stop(self):
        """Typing indicator'ı durdurur."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _keep_typing(self):
        """Her 4 saniyede bir typing action gönderir."""
        while self._running:
            try:
                await self.bot.send_chat_action(
                    chat_id=self.chat_id, action=ChatAction.TYPING
                )
                await asyncio.sleep(4)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Typing indicator hatası: {e}")
                await asyncio.sleep(4)

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *args):
        await self.stop()


# ==================== KOMUT İŞLEYİCİLER ====================

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Bot başlatma komutu."""
    welcome = (
        "🤖 **Otonom AI Kod Ajanı** aktif!\n\n"
        "Ben senin kişisel yazılım asistanınım. Şunları yapabilirim:\n\n"
        "🔧 **Yeteneklerim:**\n"
        "• Kod yazma, analiz ve debugging\n"
        "• GitHub repo yönetimi\n"
        "• Web araması ve bilgi toplama\n"
        "• Dosya oluşturma ve düzenleme\n"
        "• Güvenli anahtar saklama\n\n"
        "📋 **Komutlar:**\n"
        "/start - Botu başlat\n"
        "/help - Yardım\n"
        "/status - Sistem durumu\n"
        "/clear - Sohbet geçmişini temizle\n"
        "/secrets - Kayıtlı anahtarları listele\n"
        "/tasks - Aktif görevleri göster\n\n"
        "💬 Herhangi bir soru sor veya görev ver, hemen başlayalım!"
    )
    await update.message.reply_text(welcome, parse_mode=ParseMode.MARKDOWN)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Yardım komutu."""
    help_text = (
        "📖 **Kullanım Kılavuzu**\n\n"
        "**Doğal dilde konuş:**\n"
        "• 'Python'da bir REST API yaz'\n"
        "• 'Bu kodu analiz et: ...'\n"
        "• 'GitHub'da repo oluştur'\n"
        "• 'Web'de şunu ara: ...'\n\n"
        "**Güvenlik:**\n"
        "• API key veya şifre gönderdiğinde otomatik algılanır\n"
        "• Mesaj sansürlenir ve güvenli şekilde saklanır\n\n"
        "**Görev Yönetimi:**\n"
        "• Karmaşık görevleri adımlara bölerim\n"
        "• Sunucu yeniden başlasa bile kaldığım yerden devam ederim\n"
    )
    await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sistem durumu komutu."""
    llm_status = llm.get_status()
    status_text = (
        "📊 **Sistem Durumu**\n\n"
        f"🧠 **LLM (Mistral):**\n"
        f"  • Aktif anahtar sayısı: {llm_status['active_keys']}\n"
        f"  • Mevcut anahtar: {llm_status['current_key']}\n"
    )
    for key in llm_status["keys"]:
        emoji = "✅" if key["available"] else "🔴"
        status_text += f"  • {emoji} {key['name']}: {key['request_count']} istek, {key['error_count']} hata\n"

    status_text += f"\n🔐 **Güvenlik:** {len(list_secrets())} kayıtlı anahtar\n"
    status_text += "✅ **Bot:** Aktif ve çalışıyor"

    await update.message.reply_text(status_text, parse_mode=ParseMode.MARKDOWN)


async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sohbet geçmişini temizle."""
    chat_id = update.effective_chat.id
    memory = ConversationMemory(chat_id)
    memory.clear_history()
    await update.message.reply_text("🗑️ Sohbet geçmişi temizlendi. Yeni bir başlangıç!")


async def cmd_secrets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kayıtlı anahtarları listele."""
    secrets = list_secrets()
    if not secrets:
        await update.message.reply_text("🔐 Henüz kayıtlı anahtar yok.")
        return

    text = "🔐 **Kayıtlı Anahtarlar:**\n\n"
    for s in secrets:
        text += f"• `{s['name']}` ({s['type']})\n"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def cmd_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Aktif görevleri göster."""
    chat_id = update.effective_chat.id
    checkpoint = TaskCheckpoint(chat_id)
    tasks = checkpoint.get_pending_tasks()

    if not tasks:
        await update.message.reply_text("📋 Aktif görev yok.")
        return

    text = "📋 **Aktif Görevler:**\n\n"
    for task in tasks:
        steps = task["steps"]
        current = task["current_step"]
        total = len(steps)
        text += f"• **{task['description'][:50]}**\n"
        text += f"  Adım: {current}/{total} | ID: `{task['task_id'][:8]}...`\n\n"

    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ==================== ANA MESAJ İŞLEYİCİ ====================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ana mesaj işleyici - Tüm kullanıcı mesajlarını işler."""
    if not update.message or not update.message.text:
        return

    chat_id = update.effective_chat.id
    user_message = update.message.text
    bot = context.bot

    # 1. GÜVENLİK KONTROLÜ - Hassas veri algılama
    is_secret, secret_type = detect_secret(user_message)
    if is_secret:
        # Mesajı silmeye çalış
        try:
            await update.message.delete()
        except Exception as e:
            logger.warning(f"Mesaj silinemedi: {e}")

        # Secret'ı kaydet
        secret_name = f"auto_{secret_type}_{chat_id}"
        # Gerçek değeri çıkar
        secret_value = _extract_secret_value(user_message, secret_type)
        if secret_value:
            encrypt_secret(secret_name, secret_value)

        # Kullanıcıya bilgi ver
        censored = censor_message(user_message)
        await bot.send_message(
            chat_id=chat_id,
            text=(
                f"🔐 **Hassas veri algılandı!** ({secret_type})\n\n"
                f"• Mesajınız güvenlik için silindi/sansürlendi.\n"
                f"• Anahtar güvenli şekilde şifrelenerek kaydedildi.\n"
                f"• Kayıt adı: `{secret_name}`\n\n"
                f"Sansürlü mesaj: `{censored[:100]}...`"
            ),
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    # 2. TYPING INDICATOR BAŞLAT
    async with TypingIndicator(bot, chat_id):
        # 3. HAFIZADAN GEÇMİŞİ AL
        memory = ConversationMemory(chat_id)
        memory.add_message("user", user_message)

        # 4. ARAÇ KULLANIMI KONTROLÜ
        tool_result = await _check_and_use_tools(user_message)

        # 5. LLM'E GÖNDER
        history = memory.get_history()

        # Araç sonucu varsa context'e ekle
        if tool_result:
            history.append({
                "role": "system",
                "content": f"Araç sonucu:\n{tool_result}"
            })

        try:
            response = await llm.chat_completion(history)

            # Yanıtı hafızaya kaydet
            memory.add_message("assistant", response)

            # Yanıtı gönder (uzun mesajları böl)
            await _send_long_message(bot, chat_id, response)

        except Exception as e:
            error_msg = f"❌ Bir hata oluştu: {str(e)}\n\nLütfen tekrar deneyin."
            await bot.send_message(chat_id=chat_id, text=error_msg)
            logger.error(f"LLM hatası: {e}")


async def _check_and_use_tools(message: str) -> str:
    """Mesajda araç kullanımı gerekip gerekmediğini kontrol eder."""
    message_lower = message.lower()

    # GitHub komutları
    if any(kw in message_lower for kw in ["github", "repo", "repository"]):
        if "listele" in message_lower or "göster" in message_lower:
            return github_tool.list_repos()
        if "oluştur" in message_lower or "create" in message_lower:
            # Repo adını çıkarmaya çalış
            match = re.search(r'(?:repo|repository)\s+(?:adı|ismi|name)?\s*:?\s*(\S+)', message_lower)
            if match:
                return github_tool.create_repo(match.group(1))

    # Web arama
    if any(kw in message_lower for kw in ["ara", "search", "bul", "web'de"]):
        query = re.sub(r'^.*?(?:ara|search|bul)[:\s]*', '', message, flags=re.IGNORECASE).strip()
        if query:
            return await web_tool.search(query)

    # Kod analizi
    if "```" in message:
        code_match = re.search(r'```(?:\w+)?\n(.*?)```', message, re.DOTALL)
        if code_match:
            code = code_match.group(1)
            return code_tool.analyze_code(code)

    # URL fetch
    url_match = re.search(r'https?://\S+', message)
    if url_match and any(kw in message_lower for kw in ["oku", "getir", "fetch", "içeriğ"]):
        return await web_tool.fetch_url(url_match.group(0))

    return ""


def _extract_secret_value(text: str, secret_type: str) -> str:
    """Mesajdan secret değerini çıkarır."""
    if secret_type == "github_token":
        match = re.search(r'(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}', text)
        return match.group(0) if match else text.strip()

    if secret_type == "openai_key":
        match = re.search(r'sk-[A-Za-z0-9]{20,}', text)
        return match.group(0) if match else text.strip()

    # Generic - tüm metni kaydet
    return text.strip()


async def _send_long_message(bot: Bot, chat_id: int, text: str, max_length: int = 4000):
    """Uzun mesajları bölerek gönderir."""
    if len(text) <= max_length:
        try:
            await bot.send_message(
                chat_id=chat_id, text=text, parse_mode=ParseMode.MARKDOWN
            )
        except Exception:
            # Markdown parse hatası durumunda düz metin gönder
            await bot.send_message(chat_id=chat_id, text=text)
        return

    # Mesajı böl
    chunks = []
    while text:
        if len(text) <= max_length:
            chunks.append(text)
            break

        # En yakın satır sonundan böl
        split_pos = text.rfind("\n", 0, max_length)
        if split_pos == -1:
            split_pos = max_length

        chunks.append(text[:split_pos])
        text = text[split_pos:].lstrip()

    for chunk in chunks:
        try:
            await bot.send_message(
                chat_id=chat_id, text=chunk, parse_mode=ParseMode.MARKDOWN
            )
        except Exception:
            await bot.send_message(chat_id=chat_id, text=chunk)
        await asyncio.sleep(0.5)


# ==================== BOT OLUŞTURMA ====================

def create_bot_application() -> Application:
    """Telegram bot uygulamasını oluşturur ve yapılandırır."""
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN ortam değişkeni tanımlı değil!")

    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Komut işleyicileri
    application.add_handler(CommandHandler("start", cmd_start))
    application.add_handler(CommandHandler("help", cmd_help))
    application.add_handler(CommandHandler("status", cmd_status))
    application.add_handler(CommandHandler("clear", cmd_clear))
    application.add_handler(CommandHandler("secrets", cmd_secrets))
    application.add_handler(CommandHandler("tasks", cmd_tasks))

    # Genel mesaj işleyici
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    return application
