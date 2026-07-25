from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from src.config import config
from src.security import is_admin
from src.llm_manager import llm_manager
from src.memory import memory_manager
from src.project_manager import project_manager

class TelegramBot:
    def __init__(self, token: str):
        self.application = Application.builder().token(token).build()
        self._add_handlers()

    def _add_handlers(self):
        # Command Handlers
        self.application.add_handler(CommandHandler("start", self.start))
        self.application.add_handler(CommandHandler("newproject", self.new_project))
        self.application.add_handler(CommandHandler("projects", self.list_projects))
        self.application.add_handler(CommandHandler("switch", self.switch_project))
        self.application.add_handler(CommandHandler("secret", self.set_secret))
        self.application.add_handler(CommandHandler("secrets", self.list_secrets))
        self.application.add_handler(CommandHandler("clear", self.clear_history))
        self.application.add_handler(CommandHandler("help", self.help_command))

        # Message Handler
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))

    async def _check_admin(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
        if not is_admin(update.effective_chat.id):
            await update.message.reply_text("Üzgünüm, bu botu sadece admin kullanabilir.")
            return False
        return True

    async def _check_active_project(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
        if not project_manager.active_project_id:
            await update.message.reply_text("Lütfen önce bir proje seçin veya oluşturun. /newproject [isim] veya /switch [proje]")
            return False
        return True

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        await update.message.reply_text("Merhaba! Ben ultra profesyonel bir yazılım AI agentıyım. Size nasıl yardımcı olabilirim?")

    async def new_project(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        if not context.args:
            await update.message.reply_text("Lütfen bir proje adı belirtin. Örn: /newproject BenimProjem")
            return
        project_name = " ".join(context.args)
        project = await project_manager.create_project(project_name, f"{project_name} için yeni proje")
        await update.message.reply_text(f"'{project['name']}' projesi oluşturuldu ve aktif hale getirildi.")

    async def list_projects(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        projects = await project_manager.list_projects()
        if not projects:
            await update.message.reply_text("Henüz bir proje bulunmuyor. /newproject [isim] ile yeni bir proje oluşturabilirsiniz.")
            return
        
        project_list_text = "Mevcut Projeler:\n"
        for p in projects:
            status = "(Aktif)" if p["id"] == project_manager.active_project_id else ""
            project_list_text += f"- {p['name']} (ID: {p['id']}) {status}\n"
        await update.message.reply_text(project_list_text)

    async def switch_project(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        if not context.args:
            await update.message.reply_text("Lütfen geçmek istediğiniz projenin adını veya ID'sini belirtin. Örn: /switch BenimProjem")
            return
        project_identifier = " ".join(context.args)
        project = await project_manager.switch_project(project_identifier)
        if project:
            await update.message.reply_text(f"Proje '{project['name']}' olarak değiştirildi.")
        else:
            await update.message.reply_text(f"'{project_identifier}' adında veya ID'sinde bir proje bulunamadı.")

    async def set_secret(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        if not await self._check_active_project(update, context): return
        if len(context.args) < 2:
            await update.message.reply_text("Lütfen secret anahtarını ve değerini belirtin. Örn: /secret API_KEY abc123def456")
            return
        key_name = context.args[0]
        value = " ".join(context.args[1:])
        await project_manager.save_secret(project_manager.active_project_id, key_name, value)
        await update.message.reply_text(f"'{key_name}' secret'ı aktif projeye kaydedildi.")

    async def list_secrets(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        if not await self._check_active_project(update, context): return
        secrets = await project_manager.get_secrets(project_manager.active_project_id)
        if not secrets:
            await update.message.reply_text("Aktif projede kayıtlı secret bulunmuyor.")
            return
        
        secret_list_text = "Aktif Proje Secret'ları:\n"
        for s in secrets:
            secret_list_text += f"- {s['key_name']}\n"
        await update.message.reply_text(secret_list_text)

    async def clear_history(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        if not await self._check_active_project(update, context): return
        # TODO: Konuşma geçmişini temizleme mantığı eklenecek (Supabase'den silme)
        await update.message.reply_text("Konuşma geçmişi temizlendi (Bu özellik henüz tam olarak implement edilmedi).")

    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        help_text = (
            "Mevcut Komutlar:\n"
            "/start - Botu başlatır\n"
            "/newproject [isim] - Yeni proje oluşturur\n"
            "/projects - Mevcut projeleri listeler\n"
            "/switch [proje_adı_veya_id] - Aktif projeyi değiştirir\n"
            "/secret [anahtar] [değer] - Aktif projeye secret kaydeder\n"
            "/secrets - Aktif projenin secret anahtarlarını listeler\n"
            "/clear - Aktif projenin konuşma geçmişini temizler (WIP)\n"
            "/help - Bu yardım mesajını gösterir\n"
        )
        await update.message.reply_text(help_text)

    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        if not await self._check_active_project(update, context): return

        user_message = update.message.text
        project_id = project_manager.active_project_id

        await memory_manager.save_message(project_id, "user", user_message)

        # Önceki mesajları ve özeti al
        messages = await memory_manager.get_messages(project_id, limit=5) # Son 5 mesajı al
        summary = await memory_manager.get_latest_summary(project_id)

        llm_messages = []
        if summary:
            llm_messages.append({"role": "system", "content": f"Konuşmanın özeti: {summary}"})
        
        # Mesajları ters sırada aldığımız için düzeltiyoruz
        for msg in reversed(messages):
            llm_messages.append({"role": msg["role"], "content": msg["content"]})

        # LLM'den yanıt al
        ai_response = await llm_manager.generate_response(llm_messages)
        await memory_manager.save_message(project_id, "assistant", ai_response)

        await update.message.reply_text(ai_response)

        # Belirli aralıklarla özetleme yap (örneğin her 10 mesajda bir)
        # TODO: Daha akıllı bir özetleme tetikleme mekanizması eklenebilir
        if len(messages) >= 5: # Basit bir örnek
            await memory_manager.summarize_messages(project_id, messages)
