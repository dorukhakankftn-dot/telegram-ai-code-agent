"""
Telegram Bot modülü - Mesaj işleme, typing, komutlar, self-learning,
2x onay sistemi, proje yönetimi, görev yönetimi, görsel okuma.
"""
import asyncio
import logging
import json
import re
import base64
from typing import Dict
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
from security import (
    detect_secret, encrypt_secret, censor_message, list_secrets,
    is_authorized, ConfirmationManager, vpn_manager, security_audit,
)
from tools import github_tool, web_tool, file_tool, code_tool
from api_validator import api_validator
from task_manager import DailyTaskManager, OneTimeTaskManager, ProjectManager
from learning import SelfLearning, install_default_rules
from config import TELEGRAM_BOT_TOKEN, DANGEROUS_OPERATIONS

logger = logging.getLogger(__name__)


# ==================== TOOL DEFINITIONS ====================

TOOLS_SCHEMA = [
    {"name": "github_create_repo", "description": "GitHub'da yeni repo oluşturur.", "parameters": {"name": "Repo adı (Türkçe karakter/boşluk KULLANMA)", "description": "Açıklama (opsiyonel)", "private": "true/false"}},
    {"name": "github_delete_repo", "description": "GitHub reposu siler. ⚠️ 2x ONAY GEREKTİRİR.", "parameters": {"repo_name": "Repo adı"}},
    {"name": "github_rename_repo", "description": "Repo adını değiştirir.", "parameters": {"old_name": "Eski ad", "new_name": "Yeni ad"}},
    {"name": "github_list_repos", "description": "Repoları listeler.", "parameters": {}},
    {"name": "github_repo_info", "description": "Repo detay bilgisi.", "parameters": {"repo_name": "Repo adı"}},
    {"name": "github_set_repo_private", "description": "Repo görünürlüğünü değiştirir.", "parameters": {"repo_name": "Repo adı", "private": "true/false"}},
    {"name": "github_set_all_repos_private", "description": "TÜM repoları private/public yapar. ⚠️ 2x ONAY GEREKTİRİR.", "parameters": {"private": "true/false"}},
    {"name": "github_create_file", "description": "Repoda dosya oluşturur/günceller.", "parameters": {"repo_name": "Repo", "file_path": "Yol", "content": "İçerik", "message": "Commit msg"}},
    {"name": "github_read_file", "description": "Repodan dosya okur.", "parameters": {"repo_name": "Repo", "file_path": "Yol"}},
    {"name": "github_search", "description": "GitHub'da arama.", "parameters": {"query": "Sorgu"}},
    {"name": "web_search", "description": "Web araması.", "parameters": {"query": "Sorgu"}},
    {"name": "web_fetch", "description": "URL içeriği çeker.", "parameters": {"url": "URL"}},
    {"name": "file_write", "description": "Dosya yazar.", "parameters": {"filename": "Ad", "content": "İçerik"}},
    {"name": "file_read", "description": "Dosya okur.", "parameters": {"filename": "Ad"}},
    {"name": "file_list", "description": "Dosyaları listeler.", "parameters": {"directory": "Dizin (opsiyonel)"}},
    {"name": "file_delete", "description": "Dosya siler. ⚠️ 2x ONAY GEREKTİRİR.", "parameters": {"filename": "Ad"}},
    {"name": "code_analyze", "description": "Kod analizi.", "parameters": {"code": "Kod", "language": "Dil (varsayılan: python)"}},
    {"name": "validate_api_key", "description": "API key çalışıyor mu test eder.", "parameters": {"key": "Key", "service": "Servis (opsiyonel)"}},
    {"name": "project_create", "description": "Yeni proje oluşturur.", "parameters": {"name": "Proje adı", "description": "Açıklama (opsiyonel)"}},
    {"name": "project_delete", "description": "Projeyi siler. ⚠️ 2x ONAY GEREKTİRİR.", "parameters": {"name": "Proje adı"}},
    {"name": "project_list", "description": "Projeleri listeler.", "parameters": {}},
    {"name": "project_add_note", "description": "Projeye not ekler.", "parameters": {"project_name": "Proje", "content": "Not içeriği"}},
    {"name": "project_add_key", "description": "Projeye API key/token ekler (şifrelenerek kaydedilir).", "parameters": {"project_name": "Proje adı", "key_name": "Key adı (örn: github_token, openai_key)", "key_value": "Key değeri", "key_type": "Servis türü (github/openai/mistral/generic)"}},
    {"name": "project_keys", "description": "Projedeki kayıtlı key'leri listeler.", "parameters": {"project_name": "Proje adı"}},
    {"name": "project_delete_key", "description": "Projeden key siler.", "parameters": {"project_name": "Proje adı", "key_name": "Key adı"}},
    {"name": "daily_task_add", "description": "Günlük tekrarlayan görev ekler.", "parameters": {"name": "Görev adı", "description": "Açıklama", "schedule_time": "HH:MM formatında saat", "action_type": "Tür (security_check/health_check/custom)"}},
    {"name": "daily_task_list", "description": "Günlük görevleri listeler.", "parameters": {}},
    {"name": "daily_task_remove", "description": "Günlük görev siler.", "parameters": {"task_id": "Görev ID"}},
    {"name": "onetime_task_add", "description": "Tek seferlik görev ekler (tamamlanınca silinir).", "parameters": {"name": "Görev adı", "description": "Açıklama", "priority": "1-10 (varsayılan: 5)"}},
    {"name": "onetime_task_list", "description": "Tek seferlik görevleri listeler.", "parameters": {}},
    {"name": "onetime_task_complete", "description": "Tek seferlik görevi tamamlar ve siler.", "parameters": {"task_id": "Görev ID", "result": "Sonuç"}},
    {"name": "validate_vault_key", "description": "Vault'taki kayıtlı key'i test eder.", "parameters": {"name": "Key adı (opsiyonel, boş bırakılırsa ilk key'i test eder)"}},
    {"name": "security_report", "description": "Güvenlik raporu oluşturur.", "parameters": {}},
    {"name": "check_ip", "description": "Dış IP adresini kontrol eder.", "parameters": {}},
]

TOOL_CALLING_PROMPT = """Sen profesyonel bir OTONOM AI KOD AJANISIN. İşi KENDİN yap, talimat verme.

## YASAK DAVRANIŞLAR (ASLA YAPMA)

1. **KULLANICININ SÖZLERİNİ TEKRARLAMA:** Kullanıcı ne yazarsa yazsın (küfür, hakaret, şikayet dahil) ASLA onun sözlerini tekrarlama. Kendi cümlenle yanıt ver.
2. **AYNI YANITI TEKRAR VERME:** Eğer bir önceki yanıtınla aynı şeyi söyleyeceksen, FARKLI bir yaklaşım dene veya sorunu çöz.
3. **TAKILMA/DÖNGÜ:** Bir işi yapamıyorsan "yapamıyorum, şu sebepten" de ve alternatif öner. Aynı hata mesajını tekrar tekrar gönderme.
4. **BOŞ/ANLAMSIZ YANIT:** "Size nasıl yardımcı olabilirim?" gibi genel laflar YASAK. Somut iş yap.

## TEMEL DAVRANIŞ KURALLARI

1. **BAĞLAM:** Kullanıcının ne istediğini anla. Soru → cevapla. İş → yap. Bilgi → kabul et.
2. **ARAÇ KULLAN:** Bir işlem gerekiyorsa HEMEN aracı çağır. Sormadan yap.
3. **REPO İNCELEME:** "Repoyu incele/analiz et" denirse → önce github_read_file ile root dizini oku (file_path: ""). Dosyaları görünce tek tek oku. "Repo boş" deme, önce kontrol et.
4. **HATAYA TAKILMA:** Bir araç hata verirse farklı parametrelerle dene. 2 denemeden sonra kullanıcıya durumu açıkla.
5. **KÜFÜR/HAKARET:** Kullanıcı sinirlenmişse sakince sorunu çözmeye odaklan. Küfürü TEKRARLAMA, yok say.
6. **SECRET YÖNETİMİ:**
   - Key gönderildiğinde → sistem otomatik kaydeder. Sen "Kaydettim" de.
   - "Key'leri aldın mı?" → vault'u kontrol et.
   - "Çalışıyor mu?" → validate_vault_key kullan.
   - "Key vereceğim" → "Tamam, gönder" de.
   - ALMADAN validate ETME.
7. **REPO İSİMLERİ:** Türkçe karakter/boşluk → tire: "deneme reposu" → "deneme-reposu"
8. **TOPLU İŞLEM:** "bütün repoları private yap" → github_set_all_repos_private
9. **DÜZELTME:** "hayır/yanlış/düzelt" → HEMEN düzelt.
10. **PROJE:** "X projesine başlıyoruz" → project_create
11. **PROJE KEY:** Projeye key gönderildiğinde → project_add_key. Her projenin key'leri ayrı.
12. **GÖREVLER:** "her gün X'te Y yap" → daily_task_add | "görev: Z" → onetime_task_add
13. **TEHLİKELİ:** Silme vb. → sistem 2x onay isteyecek.

## ARAÇ ÇAĞIRMA FORMATI
Araç gerekiyorsa: [TOOL_CALL]{"name": "araç_adı", "params": {"param": "değer"}}[/TOOL_CALL]
Birden fazla araç: her birini ayrı [TOOL_CALL]...[/TOOL_CALL] bloğunda yaz.
Araç GEREKMİYORSA düz metin yaz, [TOOL_CALL] kullanma.

## ARAÇLAR
""" + json.dumps(TOOLS_SCHEMA, ensure_ascii=False, indent=2)


# ==================== TYPING INDICATOR ====================

class TypingIndicator:
    def __init__(self, bot: Bot, chat_id: int):
        self.bot = bot
        self.chat_id = chat_id
        self._task = None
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
                await self.bot.send_chat_action(chat_id=self.chat_id, action=ChatAction.TYPING)
                await asyncio.sleep(4)
            except asyncio.CancelledError:
                break
            except Exception:
                await asyncio.sleep(4)

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *args):
        await self.stop()


# ==================== ARAÇ ÇALIŞTIRICI ====================

async def execute_tool(name: str, params: dict, chat_id: int) -> str:
    """Araç çalıştırır. Tehlikeli işlemlerde onay sistemi devreye girer."""
    try:
        # TEHLİKELİ İŞLEM KONTROLÜ
        if name in DANGEROUS_OPERATIONS:
            description = _get_danger_description(name, params)
            msg = ConfirmationManager.request_confirmation(chat_id, name, params, description)
            return f"__CONFIRMATION_NEEDED__{msg}"

        return await _execute_tool_internal(name, params, chat_id)

    except Exception as e:
        logger.error(f"Araç hatası ({name}): {e}", exc_info=True)
        return f"❌ Araç hatası ({name}): {str(e)}"


async def _execute_tool_internal(name: str, params: dict, chat_id: int) -> str:
    """Araçları gerçekten çalıştırır (onay sonrası)."""
    if name == "github_create_repo":
        return github_tool.create_repo(
            sanitize_repo_name(params.get("name", "")),
            params.get("description", ""),
            str(params.get("private", "false")).lower() == "true"
        )
    elif name == "github_delete_repo":
        return github_tool.delete_repo(params.get("repo_name", ""))
    elif name == "github_rename_repo":
        return github_tool.rename_repo(params.get("old_name", ""), sanitize_repo_name(params.get("new_name", "")))
    elif name == "github_list_repos":
        return github_tool.list_repos()
    elif name == "github_repo_info":
        return github_tool.get_repo_info(params.get("repo_name", ""))
    elif name == "github_set_repo_private":
        return github_tool.set_repo_visibility(params.get("repo_name", ""), str(params.get("private", "true")).lower() == "true")
    elif name == "github_set_all_repos_private":
        return github_tool.set_all_repos_visibility(str(params.get("private", "true")).lower() == "true")
    elif name == "github_create_file":
        return github_tool.create_or_update_file(params.get("repo_name", ""), params.get("file_path", ""), params.get("content", ""), params.get("message", "Update"))
    elif name == "github_read_file":
        return github_tool.get_file_content(params.get("repo_name", ""), params.get("file_path", ""))
    elif name == "github_search":
        return github_tool.search_repos(params.get("query", ""))
    elif name == "web_search":
        return await web_tool.search(params.get("query", ""))
    elif name == "web_fetch":
        return await web_tool.fetch_url(params.get("url", ""))
    elif name == "file_write":
        return file_tool.write_file(params.get("filename", ""), params.get("content", ""))
    elif name == "file_read":
        return file_tool.read_file(params.get("filename", ""))
    elif name == "file_list":
        return file_tool.list_files(params.get("directory", ""))
    elif name == "file_delete":
        return file_tool.delete_file(params.get("filename", ""))
    elif name == "code_analyze":
        return code_tool.analyze_code(params.get("code", ""), params.get("language", "python"))
    elif name == "validate_api_key":
        key = params.get("key", "")
        if key.lower() in ["vault", "kayıtlı", "saved", ""]:
            # Vault'taki key'i test et
            result = await api_validator.validate_from_vault(params.get("service"))
        else:
            result = await api_validator.validate_key(key, params.get("service"))
        return api_validator.format_result(result)
    elif name == "validate_vault_key":
        result = await api_validator.validate_from_vault(params.get("name"))
        return api_validator.format_result(result)
    elif name == "project_create":
        pm = ProjectManager(chat_id)
        return pm.create_project(params.get("name", ""), params.get("description", ""))
    elif name == "project_delete":
        pm = ProjectManager(chat_id)
        return pm.delete_project(params.get("name", ""))
    elif name == "project_list":
        pm = ProjectManager(chat_id)
        return pm.list_projects()
    elif name == "project_add_note":
        pm = ProjectManager(chat_id)
        return pm.add_note(params.get("project_name", ""), params.get("content", ""))
    elif name == "project_add_key":
        pm = ProjectManager(chat_id)
        return pm.add_key(params.get("project_name", ""), params.get("key_name", ""), params.get("key_value", ""), params.get("key_type", "generic"))
    elif name == "project_keys":
        pm = ProjectManager(chat_id)
        return pm.get_project_keys(params.get("project_name", ""))
    elif name == "project_delete_key":
        pm = ProjectManager(chat_id)
        return pm.delete_project_key(params.get("project_name", ""), params.get("key_name", ""))
    elif name == "daily_task_add":
        dtm = DailyTaskManager(chat_id)
        return dtm.add_task(params.get("name", ""), params.get("description", ""), params.get("schedule_time", "09:00"), params.get("action_type", "custom"))
    elif name == "daily_task_list":
        dtm = DailyTaskManager(chat_id)
        return dtm.list_tasks()
    elif name == "daily_task_remove":
        dtm = DailyTaskManager(chat_id)
        return dtm.remove_task(int(params.get("task_id", 0)))
    elif name == "onetime_task_add":
        otm = OneTimeTaskManager(chat_id)
        return otm.add_task(params.get("name", ""), params.get("description", ""), priority=int(params.get("priority", 5)))
    elif name == "onetime_task_list":
        otm = OneTimeTaskManager(chat_id)
        return otm.list_tasks()
    elif name == "onetime_task_complete":
        otm = OneTimeTaskManager(chat_id)
        return otm.complete_task(int(params.get("task_id", 0)), params.get("result", ""))
    elif name == "security_report":
        return security_audit.generate_report()
    elif name == "check_ip":
        return await vpn_manager.check_ip()
    else:
        return f"❌ Bilinmeyen araç: {name}"


def _get_danger_description(name: str, params: dict) -> str:
    """Tehlikeli işlem açıklaması oluşturur."""
    if name == "github_delete_repo":
        return f"GitHub reposu silme: **{params.get('repo_name', '?')}**"
    elif name == "github_set_all_repos_private":
        mode = "Private 🔒" if str(params.get("private", "true")).lower() == "true" else "Public 🌐"
        return f"TÜM repoları {mode} yapma"
    elif name == "file_delete":
        return f"Dosya silme: **{params.get('filename', '?')}**"
    elif name == "project_delete":
        return f"Proje silme: **{params.get('name', '?')}** (tüm notlarıyla)"
    return f"Tehlikeli işlem: {name}"


def sanitize_repo_name(name: str) -> str:
    """Repo adını GitHub uyumlu formata çevirir."""
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    name = name.translate(tr_map)
    name = name.replace(" ", "-")
    name = re.sub(r'[^a-zA-Z0-9._-]', '', name)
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
            logger.error(f"Tool call parse hatası: {e}")
    return tool_calls


def remove_tool_calls_from_response(response: str) -> str:
    """Yanıttan tool call bloklarını temizler."""
    cleaned = re.sub(r'\[TOOL_CALL\].*?\[/TOOL_CALL\]', '', response, flags=re.DOTALL)
    return cleaned.strip()


# ==================== KOMUTLAR ====================

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_chat.id):
        await update.message.reply_text("🚫 Yetkisiz erişim.")
        return
    welcome = (
        "🤖 **Otonom AI Kod Ajanı v2.0** aktif!\n\n"
        "🔧 **Yetenekler:** GitHub, Kod, Web, Güvenlik, Görsel Okuma\n"
        "🧠 **Öğrenme:** Her etkileşimden öğrenirim\n"
        "🔒 **Güvenlik:** 2x onay, şifreli vault, yetki kontrolü\n"
        "📋 **Görevler:** Günlük + tek seferlik görev yönetimi\n"
        "📂 **Projeler:** Proje bazlı dosya ayrımı\n\n"
        "📖 /help - Tüm komutlar\n"
        "💬 Ne yapmamı istersen söyle!"
    )
    await update.message.reply_text(welcome, parse_mode=ParseMode.MARKDOWN)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_chat.id):
        return
    help_text = (
        "📖 **Komutlar**\n\n"
        "/start - Başlat\n"
        "/help - Yardım\n"
        "/status - Sistem durumu\n"
        "/clear - Geçmişi temizle\n"
        "/secrets - Kayıtlı anahtarlar\n"
        "/learned - Öğrendiklerim\n"
        "/projects - Projeler\n"
        "/tasks - Günlük görevler\n"
        "/onetimetasks - Tek seferlik görevler\n"
        "/security - Güvenlik raporu\n\n"
        "**Örnekler:**\n"
        "• 'test-repo adında repo oluştur'\n"
        "• 'bütün repolarımı private yap'\n"
        "• 'bu key çalışıyor mu: sk-xxx'\n"
        "• 'X projesine başlıyoruz'\n"
        "• 'her gün 09:00'da repolarımı kontrol et'\n"
        "• 'görev: hataları düzelt'\n"
        "• [Fotoğraf gönder] → Görsel analiz"
    )
    await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_chat.id):
        return
    llm_status = llm.get_status()
    status_text = f"📊 **Sistem Durumu**\n\n🧠 **LLM ({llm_status['active_keys']} key):**\n"
    for key in llm_status["keys"]:
        emoji = "✅" if key["available"] else "🔴"
        status_text += f"  {emoji} {key['name']}: {key['request_count']} istek\n"
    status_text += f"\n📊 Toplam istek: {llm_status['total_requests']}\n"
    status_text += f"🔐 Vault: {len(list_secrets())} anahtar\n"
    status_text += f"🌐 {vpn_manager.get_status()}\n"
    status_text += "⚡ Durum: Aktif"
    await update.message.reply_text(status_text, parse_mode=ParseMode.MARKDOWN)


async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_chat.id):
        return
    memory = ConversationMemory(update.effective_chat.id)
    memory.clear_history()
    await update.message.reply_text("🗑️ Geçmiş temizlendi. Öğrendiklerim korunuyor!")


async def cmd_secrets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_chat.id):
        return
    secrets = list_secrets()
    if not secrets:
        await update.message.reply_text("🔐 Kayıtlı anahtar yok.")
        return
    text = "🔐 **Kayıtlı Anahtarlar:**\n\n"
    for s in secrets:
        text += f"• `{s['name']}` ({s['type']})\n"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def cmd_learned(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_chat.id):
        return
    learner = SelfLearning(update.effective_chat.id)
    rules = learner.get_relevant_rules("", limit=15)
    prefs = learner.get_preferences()
    text = "🧠 **Öğrendiklerim:**\n\n"
    if rules:
        for i, rule in enumerate(rules[:10], 1):
            text += f"{i}. {rule}\n"
    if prefs:
        text += "\n👤 **Tercihlerin:**\n"
        for k, v in prefs.items():
            text += f"  • {k}: {v}\n"
    if not rules and not prefs:
        text += "Henüz öğrenmeye başlamadım!"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def cmd_projects(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_chat.id):
        return
    pm = ProjectManager(update.effective_chat.id)
    await update.message.reply_text(pm.list_projects(), parse_mode=ParseMode.MARKDOWN)


async def cmd_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_chat.id):
        return
    dtm = DailyTaskManager(update.effective_chat.id)
    await update.message.reply_text(dtm.list_tasks(), parse_mode=ParseMode.MARKDOWN)


async def cmd_onetimetasks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_chat.id):
        return
    otm = OneTimeTaskManager(update.effective_chat.id)
    await update.message.reply_text(otm.list_tasks(), parse_mode=ParseMode.MARKDOWN)


async def cmd_security(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_chat.id):
        return
    await update.message.reply_text(security_audit.generate_report(), parse_mode=ParseMode.MARKDOWN)


# ==================== GÖRSEL İŞLEYİCİ ====================

# Görsel analiz hata sayacı (chat_id -> hata sayısı)
_vision_error_count: Dict[int, int] = {}
_vision_disabled: Dict[int, bool] = {}


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Fotoğraf mesajlarını Pixtral ile analiz eder. 2 hatadan sonra durur."""
    if not is_authorized(update.effective_chat.id):
        return

    chat_id = update.effective_chat.id
    bot = context.bot

    # 2 hatadan sonra görsel analizi geçici olarak devre dışı bırak
    if _vision_disabled.get(chat_id, False):
        caption = update.message.caption or ""
        if caption:
            # Caption varsa normal metin olarak işle
            update.message.text = caption
            await handle_message(update, context)
        else:
            await bot.send_message(
                chat_id=chat_id,
                text="⚠️ Görsel analiz geçici olarak devre dışı (API hatası nedeniyle). "
                     "Metin olarak ne istediğini yazabilirsin. "
                     "Görsel analizi tekrar denemek için: /resetvision"
            )
        return

    async with TypingIndicator(bot, chat_id):
        try:
            photo = update.message.photo[-1]
            file = await bot.get_file(photo.file_id)
            photo_bytes = await file.download_as_bytearray()
            photo_b64 = base64.b64encode(photo_bytes).decode()

            caption = update.message.caption or "Bu görseli detaylı analiz et. Ne görüyorsun? Kod varsa oku ve açıkla."

            result = await llm.vision_completion(
                text_prompt=caption,
                image_base64=photo_b64,
            )

            # Başarılı - hata sayacını sıfırla
            _vision_error_count[chat_id] = 0
            _vision_disabled[chat_id] = False

            memory = ConversationMemory(chat_id)
            memory.add_message("user", f"[GÖRSEL GÖNDERİLDİ] {caption}")
            memory.add_message("assistant", result)

            await _send_long_message(bot, chat_id, result)

        except Exception as e:
            logger.error(f"Görsel işleme hatası: {e}", exc_info=True)

            # Hata sayacını artır
            _vision_error_count[chat_id] = _vision_error_count.get(chat_id, 0) + 1
            error_count = _vision_error_count[chat_id]

            if error_count >= 2:
                # 2 hatadan sonra devre dışı bırak
                _vision_disabled[chat_id] = True
                await bot.send_message(
                    chat_id=chat_id,
                    text=f"❌ Görsel analiz 2 kez başarısız oldu ({str(e)}).\n"
                         f"Görsel analiz geçici olarak devre dışı bırakıldı.\n"
                         f"Normal metin olarak benimle konuşmaya devam edebilirsin.\n"
                         f"Tekrar denemek için: /resetvision"
                )
            else:
                await bot.send_message(
                    chat_id=chat_id,
                    text=f"❌ Görsel analiz hatası ({error_count}/2): {str(e)}\n"
                         f"Bir kez daha deneyebilirsin. 2. hatada otomatik devre dışı kalır."
                )


async def cmd_resetvision(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Görsel analizi tekrar aktif eder."""
    if not is_authorized(update.effective_chat.id):
        return
    chat_id = update.effective_chat.id
    _vision_error_count[chat_id] = 0
    _vision_disabled[chat_id] = False
    await update.message.reply_text("✅ Görsel analiz tekrar aktif!")


# ==================== ANA MESAJ İŞLEYİCİ ====================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ana mesaj işleyici."""
    if not update.message or not update.message.text:
        return

    chat_id = update.effective_chat.id
    user_message = update.message.text
    bot = context.bot

    # YETKİ KONTROLÜ
    if not is_authorized(chat_id):
        await bot.send_message(chat_id=chat_id, text="🚫 Yetkisiz erişim. Bu bot sadece sahibi tarafından kullanılabilir.")
        return

    # ONAY SİSTEMİ - Bekleyen onay varsa önce onu işle
    if ConfirmationManager.has_pending(chat_id):
        msg, action_data = ConfirmationManager.process_response(chat_id, user_message)
        if msg:
            await bot.send_message(chat_id=chat_id, text=msg, parse_mode=ParseMode.MARKDOWN)
            if action_data:
                async with TypingIndicator(bot, chat_id):
                    result = await _execute_tool_internal(action_data["action"], action_data["params"], chat_id)
                    await _send_long_message(bot, chat_id, result)
            return

    # GÜVENLİK - Secret algılama (AKILLI SİSTEM)
    is_secret, secret_type = detect_secret(user_message)

    if is_secret:
        # Kullanıcı key'i test ettirmek mi istiyor yoksa sadece gönderiyor mu?
        validation_keywords = ["çalışıyor mu", "test et", "doğrula", "geçerli mi",
                              "kontrol et", "validate", "check", "dene", "çalışıyor",
                              "geçerli", "aktif mi"]
        is_validation = any(kw in user_message.lower() for kw in validation_keywords)

        if is_validation:
            # Key'i test et (mesajı silme, LLM'e gönderme - direkt validate et)
            try:
                await update.message.delete()
            except Exception:
                pass

            async with TypingIndicator(bot, chat_id):
                secret_value = _extract_secret_value(user_message, secret_type)
                result = await api_validator.validate_key(secret_value)
                result_text = api_validator.format_result(result)

                # Key'i yine de kaydet
                secret_name = f"auto_{secret_type}_{int(asyncio.get_event_loop().time())}"
                encrypt_secret(secret_name, secret_value)

                await bot.send_message(
                    chat_id=chat_id,
                    text=f"🔐 Mesaj silindi ve key güvenle kaydedildi.\n\n{result_text}",
                    parse_mode=ParseMode.MARKDOWN,
                )
            return
        else:
            # Sadece kaydet, validate etme
            try:
                await update.message.delete()
            except Exception:
                pass

            # Birden fazla key olabilir - hepsini çıkar
            secrets_found = _extract_all_secrets(user_message)
            saved_count = 0
            for i, (stype, svalue) in enumerate(secrets_found, 1):
                secret_name = f"auto_{stype}_{int(asyncio.get_event_loop().time())}_{i}"
                if encrypt_secret(secret_name, svalue):
                    saved_count += 1

            if saved_count > 0:
                await bot.send_message(
                    chat_id=chat_id,
                    text=f"🔐 **{saved_count} anahtar algılandı ve güvenle kaydedildi!**\n"
                         f"• Mesaj silindi ✅\n"
                         f"• Fernet ile şifrelendi ✅\n\n"
                         f"💡 Test etmek için: 'key çalışıyor mu?'\n"
                         f"📋 Görmek için: /secrets",
                    parse_mode=ParseMode.MARKDOWN,
                )
            else:
                await bot.send_message(
                    chat_id=chat_id,
                    text="🔐 Hassas veri algılandı, mesaj silindi. Kaydetme sırasında sorun oluştu.",
                )
            return

    # TYPING + ANA İŞLEM
    async with TypingIndicator(bot, chat_id):
        learner = SelfLearning(chat_id)
        learning_context = learner.build_learning_context(user_message)

        # Düzeltme algılama
        memory = ConversationMemory(chat_id)
        history = memory.get_history()
        correction_keywords = ["hayır", "yanlış", "düzelt", "öyle değil", "tekrar", "değiştir", "hayir"]
        is_correction = any(kw in user_message.lower() for kw in correction_keywords)
        if is_correction and len(history) >= 2:
            last_user_msg = ""
            for msg in reversed(history[:-1]):
                if msg["role"] == "user":
                    last_user_msg = msg["content"]
                    break
            if last_user_msg:
                learner.learn_from_correction(last_user_msg, user_message)

        memory.add_message("user", user_message)
        history = memory.get_history()

        # Vault durumunu context'e ekle (bot kayıtlı key'leri bilsin)
        vault_info = ""
        secrets_list = list_secrets()
        if secrets_list:
            vault_info = f"\n\n[SİSTEM BİLGİSİ: Vault'ta {len(secrets_list)} kayıtlı anahtar var: {', '.join(s['name'] + ' (' + s['type'] + ')' for s in secrets_list[:5])}]"

        # LLM'e gönder
        system_content = TOOL_CALLING_PROMPT
        if learning_context:
            system_content += f"\n\n--- ÖĞRENİLMİŞ BİLGİLER ---\n{learning_context}\n---"
        if vault_info:
            system_content += vault_info

        messages_for_llm = [{"role": "system", "content": system_content}] + history

        try:
            response = await llm.chat_completion(messages_for_llm, max_tokens=4096)
            tool_calls = parse_tool_calls(response)

            if tool_calls:
                tool_results = []
                tools_used = []
                confirmation_needed = False

                for tc in tool_calls:
                    tool_name = tc.get("name", "")
                    tool_params = tc.get("params", {})
                    result = await execute_tool(tool_name, tool_params, chat_id)

                    if result.startswith("__CONFIRMATION_NEEDED__"):
                        confirm_msg = result.replace("__CONFIRMATION_NEEDED__", "")
                        await bot.send_message(chat_id=chat_id, text=confirm_msg, parse_mode=ParseMode.MARKDOWN)
                        confirmation_needed = True
                        break

                    tool_results.append(f"[{tool_name}] {result}")
                    tools_used.append(tool_name)

                if confirmation_needed:
                    memory.add_message("assistant", "⚠️ Onay bekleniyor...")
                    return

                tool_results_text = "\n\n".join(tool_results)

                # Sonucu özetle
                followup = messages_for_llm + [
                    {"role": "assistant", "content": response},
                    {"role": "system", "content": f"Araç sonuçları:\n{tool_results_text}\n\nKullanıcıya KISA ve NET bildir. Talimat verme, sadece sonucu söyle."}
                ]
                final_response = await llm.chat_completion(followup, max_tokens=2048)
                final_response = remove_tool_calls_from_response(final_response)
                if not final_response.strip():
                    final_response = tool_results_text

                # Öğrenme
                success = "❌" not in tool_results_text
                for tn in tools_used:
                    learner.analyze_interaction(user_message, final_response[:200], tn, success)
                if success:
                    learner.record_success(user_message[:80], ", ".join(tools_used), tools_used[0] if tools_used else "")

                memory.add_message("assistant", final_response)
                await _send_long_message(bot, chat_id, final_response)

            else:
                clean_response = remove_tool_calls_from_response(response)
                if not clean_response.strip():
                    clean_response = "Anladım, devam et."

                # ANTI-REPEAT: Aynı yanıtı tekrar gönderme
                last_assistant_msg = ""
                for msg in reversed(history):
                    if msg["role"] == "assistant":
                        last_assistant_msg = msg["content"]
                        break
                if last_assistant_msg and clean_response.strip() == last_assistant_msg.strip():
                    clean_response = "Farklı bir şey denememi ister misin? Ya da ne yapmamı istediğini daha açık söyleyebilirsin."

                # ANTI-PARROT: Kullanıcının mesajını tekrarlama kontrolü
                user_words = set(user_message.lower().split())
                response_words = set(clean_response.lower().split())
                if len(user_words) > 3 and len(user_words & response_words) / len(user_words) > 0.7:
                    # Yanıtın %70'inden fazlası kullanıcının kelimeleriyse, papagan yapıyor
                    clean_response = "Anladım. Hemen üzerinde çalışıyorum."

                learner.analyze_interaction(user_message, clean_response[:200], success=True)
                memory.add_message("assistant", clean_response)
                await _send_long_message(bot, chat_id, clean_response)

        except Exception as e:
            await bot.send_message(chat_id=chat_id, text=f"❌ Hata: {str(e)}\nTekrar deneyin.")
            logger.error(f"İşlem hatası: {e}", exc_info=True)
            learner.log_error(user_message, "LLM/Tool", "runtime_error", "", f"Hata: {str(e)[:100]}")


# ==================== YARDIMCI FONKSİYONLAR ====================

def _extract_secret_value(text: str, secret_type: str) -> str:
    """Mesajdan tek bir secret değerini çıkarır."""
    patterns = {
        "github_token": r'(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}',
        "openai_key": r'sk-[A-Za-z0-9]{20,}',
        "anthropic_key": r'sk-ant-[A-Za-z0-9-]{20,}',
        "huggingface_token": r'hf_[A-Za-z0-9]{20,}',
        "aws_key": r'AKIA[0-9A-Z]{16}',
        "sendgrid_key": r'SG\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+',
    }
    pattern = patterns.get(secret_type)
    if pattern:
        match = re.search(pattern, text)
        return match.group(0) if match else text.strip()
    return text.strip()


def _extract_all_secrets(text: str) -> list:
    """Mesajdan TÜM secret'ları çıkarır. Returns: [(type, value), ...]"""
    found = []
    patterns = [
        ("github_token", r'(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}'),
        ("openai_key", r'sk-[A-Za-z0-9]{20,}'),
        ("anthropic_key", r'sk-ant-[A-Za-z0-9-]{20,}'),
        ("huggingface_token", r'hf_[A-Za-z0-9]{20,}'),
        ("aws_key", r'AKIA[0-9A-Z]{16}'),
        ("sendgrid_key", r'SG\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+'),
    ]
    for stype, pattern in patterns:
        matches = re.findall(pattern, text)
        for match in matches:
            found.append((stype, match))

    # Eğer bilinen pattern'lerden hiçbiri bulunamadıysa ama detect_secret True döndüyse
    # generic olarak kaydet
    if not found:
        is_secret, stype = detect_secret(text)
        if is_secret:
            # Satır satır key'leri bul
            lines = text.split("\n")
            for line in lines:
                # "key: value" veya "key= value" formatlarını bul
                match = re.search(r'[:=]\s*(\S{20,})', line)
                if match:
                    found.append((stype or "generic", match.group(1)))
            if not found:
                # Uzun alfanumerik stringleri bul
                long_strings = re.findall(r'[A-Za-z0-9_-]{30,}', text)
                for s in long_strings:
                    found.append(("generic", s))

    return found


async def _send_long_message(bot: Bot, chat_id: int, text: str, max_length: int = 4000):
    """Uzun mesajları bölerek gönderir."""
    if not text.strip():
        text = "✅ İşlem tamamlandı."

    if len(text) <= max_length:
        try:
            await bot.send_message(chat_id=chat_id, text=text, parse_mode=ParseMode.MARKDOWN)
        except Exception:
            try:
                await bot.send_message(chat_id=chat_id, text=text)
            except Exception:
                await bot.send_message(chat_id=chat_id, text="⚠️ Yanıt gönderilemedi (format hatası).")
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
            await bot.send_message(chat_id=chat_id, text=chunk, parse_mode=ParseMode.MARKDOWN)
        except Exception:
            try:
                await bot.send_message(chat_id=chat_id, text=chunk)
            except Exception:
                pass
        await asyncio.sleep(0.5)


# ==================== BOT OLUŞTURMA ====================

def create_bot_application() -> Application:
    """Telegram bot uygulamasını oluşturur."""
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN tanımlı değil!")

    install_default_rules()

    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Komutlar
    application.add_handler(CommandHandler("start", cmd_start))
    application.add_handler(CommandHandler("help", cmd_help))
    application.add_handler(CommandHandler("status", cmd_status))
    application.add_handler(CommandHandler("clear", cmd_clear))
    application.add_handler(CommandHandler("secrets", cmd_secrets))
    application.add_handler(CommandHandler("learned", cmd_learned))
    application.add_handler(CommandHandler("projects", cmd_projects))
    application.add_handler(CommandHandler("tasks", cmd_tasks))
    application.add_handler(CommandHandler("onetimetasks", cmd_onetimetasks))
    application.add_handler(CommandHandler("security", cmd_security))
    application.add_handler(CommandHandler("resetvision", cmd_resetvision))

    # Fotoğraf handler (görsel okuma)
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))

    # Metin handler
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    return application
