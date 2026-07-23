"""
Telegram Bot modülü - Mesaj işleme, typing durumu ve komut yönetimi.
Bot araçları doğrudan kendisi çalıştırır, kullanıcıya kod/talimat vermez.
"""
import asyncio
import logging
import json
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


# ==================== TOOL DEFINITIONS FOR LLM ====================

TOOLS_SCHEMA = [
    {
        "name": "github_create_repo",
        "description": "GitHub'da yeni bir repo oluşturur. Kullanıcı repo oluşturmak istediğinde bunu çağır.",
        "parameters": {
            "name": "Repo adı (Türkçe karakter ve boşluk KULLANMA, tire veya alt çizgi kullan)",
            "description": "Repo açıklaması (opsiyonel)",
            "private": "true veya false (varsayılan: false)"
        }
    },
    {
        "name": "github_delete_repo",
        "description": "GitHub'da bir repoyu siler.",
        "parameters": {
            "repo_name": "Silinecek repo adı"
        }
    },
    {
        "name": "github_rename_repo",
        "description": "GitHub'da bir reponun adını değiştirir.",
        "parameters": {
            "old_name": "Mevcut repo adı",
            "new_name": "Yeni repo adı"
        }
    },
    {
        "name": "github_list_repos",
        "description": "Kullanıcının GitHub repolarını listeler.",
        "parameters": {}
    },
    {
        "name": "github_set_repo_private",
        "description": "Bir repoyu private veya public yapar.",
        "parameters": {
            "repo_name": "Repo adı",
            "private": "true veya false"
        }
    },
    {
        "name": "github_set_all_repos_private",
        "description": "TÜM repoları private veya public yapar. Kullanıcı 'bütün repoları private yap' gibi bir şey dediğinde bunu çağır.",
        "parameters": {
            "private": "true veya false"
        }
    },
    {
        "name": "github_create_file",
        "description": "GitHub reposunda dosya oluşturur veya günceller.",
        "parameters": {
            "repo_name": "Repo adı",
            "file_path": "Dosya yolu (örn: src/main.py)",
            "content": "Dosya içeriği",
            "message": "Commit mesajı"
        }
    },
    {
        "name": "github_read_file",
        "description": "GitHub reposundan dosya okur.",
        "parameters": {
            "repo_name": "Repo adı",
            "file_path": "Dosya yolu"
        }
    },
    {
        "name": "github_search",
        "description": "GitHub'da repo arar.",
        "parameters": {
            "query": "Arama sorgusu"
        }
    },
    {
        "name": "web_search",
        "description": "Web'de arama yapar.",
        "parameters": {
            "query": "Arama sorgusu"
        }
    },
    {
        "name": "web_fetch",
        "description": "Bir URL'nin içeriğini çeker.",
        "parameters": {
            "url": "Çekilecek URL"
        }
    },
    {
        "name": "file_write",
        "description": "Dosya oluşturur/yazar.",
        "parameters": {
            "filename": "Dosya adı",
            "content": "Dosya içeriği"
        }
    },
    {
        "name": "file_read",
        "description": "Dosya okur.",
        "parameters": {
            "filename": "Dosya adı"
        }
    },
    {
        "name": "code_analyze",
        "description": "Kodu analiz eder.",
        "parameters": {
            "code": "Analiz edilecek kod",
            "language": "Programlama dili (varsayılan: python)"
        }
    }
]

TOOL_CALLING_PROMPT = """
Sen bir OTONOM AJAN'sın. Kullanıcının isteklerini KENDİN yaparsın. Asla kullanıcıya "şunu yapın" veya kod verme - İŞİ KENDİN YAP.

Kullanılabilir araçların:
""" + json.dumps(TOOLS_SCHEMA, ensure_ascii=False, indent=2) + """

KURALLAR:
1. Bir araç kullanman gerekiyorsa, yanıtını MUTLAKA şu formatta ver:
   [TOOL_CALL]{"name": "araç_adı", "params": {"param1": "değer1"}}[/TOOL_CALL]
2. Birden fazla araç çağırman gerekiyorsa, her birini ayrı satırda yaz.
3. Araç çağırmana gerek yoksa (sohbet, bilgi verme vb.) normal yanıt ver.
4. ASLA kullanıcıya "şu kodu çalıştırın" veya "şu adımları izleyin" deme. İşi KENDİN yap.
5. Repo adlarında Türkçe karakter ve boşluk KULLANMA. "deneme reposu" → "deneme-reposu" olmalı.
6. Kullanıcı "bütün repoları private yap" derse github_set_all_repos_private aracını kullan.
7. Kullanıcı bir repo oluşturmak isterse, adı düzgün formata çevir ve github_create_repo kullan.
"""


# ==================== TYPING INDICATOR ====================

class TypingIndicator:
    """Sürekli 'yazıyor...' durumunu aktif tutan yardımcı sınıf."""

    def __init__(self, bot: Bot, chat_id: int):
        self.bot = bot
        self.chat_id = chat_id
        self._task: asyncio.Task = None
        self._running = False

    async def start(self):
        self._running = True
        self._task = asyncio.create_task(self._keep_typing())

    async def stop(self):
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _keep_typing(self):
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


# ==================== ARAÇ ÇALIŞTIRICI ====================

async def execute_tool(name: str, params: dict) -> str:
    """Araç adına göre ilgili fonksiyonu çalıştırır."""
    try:
        if name == "github_create_repo":
            repo_name = params.get("name", "")
            # Türkçe karakter ve boşlukları temizle
            repo_name = sanitize_repo_name(repo_name)
            description = params.get("description", "")
            private = str(params.get("private", "false")).lower() == "true"
            return github_tool.create_repo(repo_name, description, private)

        elif name == "github_delete_repo":
            return github_tool.delete_repo(params.get("repo_name", ""))

        elif name == "github_rename_repo":
            old_name = params.get("old_name", "")
            new_name = sanitize_repo_name(params.get("new_name", ""))
            return github_tool.rename_repo(old_name, new_name)

        elif name == "github_list_repos":
            return github_tool.list_repos()

        elif name == "github_set_repo_private":
            repo_name = params.get("repo_name", "")
            private = str(params.get("private", "true")).lower() == "true"
            return github_tool.set_repo_visibility(repo_name, private)

        elif name == "github_set_all_repos_private":
            private = str(params.get("private", "true")).lower() == "true"
            return github_tool.set_all_repos_visibility(private)

        elif name == "github_create_file":
            return github_tool.create_or_update_file(
                params.get("repo_name", ""),
                params.get("file_path", ""),
                params.get("content", ""),
                params.get("message", "Update file"),
            )

        elif name == "github_read_file":
            return github_tool.get_file_content(
                params.get("repo_name", ""),
                params.get("file_path", ""),
            )

        elif name == "github_search":
            return github_tool.search_repos(params.get("query", ""))

        elif name == "web_search":
            return await web_tool.search(params.get("query", ""))

        elif name == "web_fetch":
            return await web_tool.fetch_url(params.get("url", ""))

        elif name == "file_write":
            return file_tool.write_file(
                params.get("filename", ""),
                params.get("content", ""),
            )

        elif name == "file_read":
            return file_tool.read_file(params.get("filename", ""))

        elif name == "code_analyze":
            return code_tool.analyze_code(
                params.get("code", ""),
                params.get("language", "python"),
            )

        else:
            return f"❌ Bilinmeyen araç: {name}"

    except Exception as e:
        return f"❌ Araç çalıştırma hatası ({name}): {str(e)}"


def sanitize_repo_name(name: str) -> str:
    """Repo adını GitHub uyumlu formata çevirir."""
    # Türkçe karakterleri dönüştür
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    name = name.translate(tr_map)
    # Boşlukları tire yap
    name = name.replace(" ", "-")
    # Geçersiz karakterleri kaldır
    name = re.sub(r'[^a-zA-Z0-9._-]', '', name)
    # Başta/sonda tire kaldır
    name = name.strip("-.")
    return name or "new-repo"


def parse_tool_calls(response: str) -> list:
    """LLM yanıtından tool call'ları parse eder."""
    tool_calls = []
    pattern = r'\[TOOL_CALL\](.*?)\[/TOOL_CALL\]'
    matches = re.findall(pattern, response, re.DOTALL)

    for match in matches:
        try:
            data = json.loads(match.strip())
            tool_calls.append(data)
        except json.JSONDecodeError as e:
            logger.error(f"Tool call parse hatası: {e} - Data: {match}")

    return tool_calls


def remove_tool_calls_from_response(response: str) -> str:
    """Yanıttan tool call bloklarını temizler."""
    cleaned = re.sub(r'\[TOOL_CALL\].*?\[/TOOL_CALL\]', '', response, flags=re.DOTALL)
    return cleaned.strip()


# ==================== KOMUT İŞLEYİCİLER ====================

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome = (
        "🤖 **Otonom AI Kod Ajanı** aktif!\n\n"
        "Ben senin kişisel yazılım asistanınım. İstediğin işi KENDİM yaparım.\n\n"
        "🔧 **Yapabileceklerim:**\n"
        "• GitHub'da repo oluşturma/silme/düzenleme\n"
        "• Tüm repoları private/public yapma\n"
        "• Kod yazma, analiz ve debugging\n"
        "• Web araması ve bilgi toplama\n"
        "• Dosya oluşturma ve düzenleme\n"
        "• Güvenli anahtar saklama\n\n"
        "📋 **Komutlar:**\n"
        "/start - Botu başlat\n"
        "/help - Yardım\n"
        "/status - Sistem durumu\n"
        "/clear - Sohbet geçmişini temizle\n"
        "/secrets - Kayıtlı anahtarları listele\n\n"
        "💬 Ne yapmamı istersen söyle, hemen yaparım!"
    )
    await update.message.reply_text(welcome, parse_mode=ParseMode.MARKDOWN)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "📖 **Kullanım Kılavuzu**\n\n"
        "**Doğal dilde söyle, ben yapayım:**\n"
        "• 'deneme-reposu adında bir repo oluştur'\n"
        "• 'bütün repolarımı private yap'\n"
        "• 'şu repoyu sil: repo-adi'\n"
        "• 'web'de Python FastAPI ara'\n"
        "• 'bu kodu analiz et: ...'\n\n"
        "**Önemli:** Ben sana talimat vermem, işi kendim yaparım! 🚀\n\n"
        "**Güvenlik:**\n"
        "• API key veya şifre gönderdiğinde otomatik algılanır\n"
        "• Mesaj sansürlenir ve güvenli şekilde saklanır\n"
    )
    await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
    chat_id = update.effective_chat.id
    memory = ConversationMemory(chat_id)
    memory.clear_history()
    await update.message.reply_text("🗑️ Sohbet geçmişi temizlendi. Yeni bir başlangıç!")


async def cmd_secrets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    secrets = list_secrets()
    if not secrets:
        await update.message.reply_text("🔐 Henüz kayıtlı anahtar yok.")
        return

    text = "🔐 **Kayıtlı Anahtarlar:**\n\n"
    for s in secrets:
        text += f"• `{s['name']}` ({s['type']})\n"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ==================== ANA MESAJ İŞLEYİCİ ====================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ana mesaj işleyici - Araçları otomatik çalıştırır."""
    if not update.message or not update.message.text:
        return

    chat_id = update.effective_chat.id
    user_message = update.message.text
    bot = context.bot

    # 1. GÜVENLİK KONTROLÜ
    is_secret, secret_type = detect_secret(user_message)
    if is_secret:
        try:
            await update.message.delete()
        except Exception as e:
            logger.warning(f"Mesaj silinemedi: {e}")

        secret_name = f"auto_{secret_type}_{chat_id}"
        secret_value = _extract_secret_value(user_message, secret_type)
        if secret_value:
            encrypt_secret(secret_name, secret_value)

        censored = censor_message(user_message)
        await bot.send_message(
            chat_id=chat_id,
            text=(
                f"🔐 **Hassas veri algılandı!** ({secret_type})\n\n"
                f"• Mesajınız güvenlik için silindi.\n"
                f"• Anahtar güvenli şekilde şifrelenerek kaydedildi.\n"
                f"• Kayıt adı: `{secret_name}`"
            ),
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    # 2. TYPING INDICATOR + İŞLEM
    async with TypingIndicator(bot, chat_id):
        # 3. HAFIZA
        memory = ConversationMemory(chat_id)
        memory.add_message("user", user_message)
        history = memory.get_history()

        # 4. LLM'E GÖNDER (Tool calling prompt ile)
        messages_for_llm = [{"role": "system", "content": TOOL_CALLING_PROMPT}] + history

        try:
            # İlk LLM çağrısı
            response = await llm.chat_completion(messages_for_llm, max_tokens=4096)

            # 5. TOOL CALL PARSE ET VE ÇALIŞTIR
            tool_calls = parse_tool_calls(response)

            if tool_calls:
                # Araçları çalıştır
                tool_results = []
                for tc in tool_calls:
                    tool_name = tc.get("name", "")
                    tool_params = tc.get("params", {})
                    logger.info(f"Araç çalıştırılıyor: {tool_name} - Params: {tool_params}")
                    result = await execute_tool(tool_name, tool_params)
                    tool_results.append(f"[{tool_name}] {result}")

                # Araç sonuçlarını LLM'e gönder, kullanıcıya özet yaptır
                tool_results_text = "\n\n".join(tool_results)
                
                followup_messages = messages_for_llm + [
                    {"role": "assistant", "content": response},
                    {"role": "system", "content": f"Araç sonuçları:\n{tool_results_text}\n\nKullanıcıya sonucu kısa ve net özetle. Tekrar araç çağırma."}
                ]

                final_response = await llm.chat_completion(followup_messages, max_tokens=2048)
                final_response = remove_tool_calls_from_response(final_response)

                # Eğer final_response boşsa direkt tool sonuçlarını göster
                if not final_response.strip():
                    final_response = tool_results_text

                memory.add_message("assistant", final_response)
                await _send_long_message(bot, chat_id, final_response)

            else:
                # Araç çağrısı yok, direkt yanıt
                clean_response = remove_tool_calls_from_response(response)
                memory.add_message("assistant", clean_response)
                await _send_long_message(bot, chat_id, clean_response)

        except Exception as e:
            error_msg = f"❌ Bir hata oluştu: {str(e)}\n\nLütfen tekrar deneyin."
            await bot.send_message(chat_id=chat_id, text=error_msg)
            logger.error(f"İşlem hatası: {e}", exc_info=True)


def _extract_secret_value(text: str, secret_type: str) -> str:
    """Mesajdan secret değerini çıkarır."""
    if secret_type == "github_token":
        match = re.search(r'(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}', text)
        return match.group(0) if match else text.strip()

    if secret_type == "openai_key":
        match = re.search(r'sk-[A-Za-z0-9]{20,}', text)
        return match.group(0) if match else text.strip()

    return text.strip()


async def _send_long_message(bot: Bot, chat_id: int, text: str, max_length: int = 4000):
    """Uzun mesajları bölerek gönderir."""
    if len(text) <= max_length:
        try:
            await bot.send_message(
                chat_id=chat_id, text=text, parse_mode=ParseMode.MARKDOWN
            )
        except Exception:
            await bot.send_message(chat_id=chat_id, text=text)
        return

    chunks = []
    while text:
        if len(text) <= max_length:
            chunks.append(text)
            break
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
    """Telegram bot uygulamasını oluşturur."""
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN ortam değişkeni tanımlı değil!")

    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", cmd_start))
    application.add_handler(CommandHandler("help", cmd_help))
    application.add_handler(CommandHandler("status", cmd_status))
    application.add_handler(CommandHandler("clear", cmd_clear))
    application.add_handler(CommandHandler("secrets", cmd_secrets))

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    return application
