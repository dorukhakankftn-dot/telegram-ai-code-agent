from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from src.config import config
from src.security import is_admin, detect_and_mask_secrets
from src.llm_manager import llm_manager
from src.memory import memory_manager
from src.project_manager import project_manager
from src.tools import AgentTools
import json
import asyncio
import re

# Telegram mesaj limiti
TELEGRAM_MAX_LENGTH = 4096

def split_long_message(text: str) -> list[str]:
    """Telegram 4096 karakter limitini aşan mesajları böler."""
    if len(text) <= TELEGRAM_MAX_LENGTH:
        return [text]
    
    parts = []
    lines = text.split('\n')
    current_part = ""
    
    for line in lines:
        # Eğer tek satır bile limiti aşıyorsa, kelime kelime böl
        if len(line) > TELEGRAM_MAX_LENGTH:
            if current_part:
                parts.append(current_part)
                current_part = ""
            
            # Uzun satırı kelime kelime ekle
            words = line.split(' ')
            temp_line = ""
            for word in words:
                if len(temp_line) + len(word) + 1 <= TELEGRAM_MAX_LENGTH:
                    temp_line += (" " if temp_line else "") + word
                else:
                    if temp_line:
                        parts.append(temp_line)
                    temp_line = word
            if temp_line:
                current_part = temp_line
        elif len(current_part) + len(line) + 1 <= TELEGRAM_MAX_LENGTH:
            current_part += ("\n" if current_part else "") + line
        else:
            parts.append(current_part)
            current_part = line
    
    if current_part:
        parts.append(current_part)
    
    return parts

class TelegramBot:
    def __init__(self, token: str):
        self.application = Application.builder().token(token).build()
        self.agent_tools = AgentTools()
        self._add_handlers()
    
    async def _send_long_message(self, update: Update, text: str):
        """Uzun mesajları parçalara bölerek gönderir."""
        parts = split_long_message(text)
        for i, part in enumerate(parts):
            if len(parts) > 1:
                part = f"[{i+1}/{len(parts)}]\n\n{part}"
            try:
                await update.message.reply_text(part)
            except Exception as e:
                print(f"Mesaj gönderme hatası: {e}")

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
        self.application.add_handler(CommandHandler("task", self.add_task))
        self.application.add_handler(CommandHandler("tasks", self.list_tasks))
        self.application.add_handler(CommandHandler("done", self.complete_task))
        self.application.add_handler(CommandHandler("learn", self.learn_command))
        self.application.add_handler(CommandHandler("learned", self.list_learned))
        self.application.add_handler(CommandHandler("remember", self.remember_info))

        # Message Handlers
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_text_message))
        self.application.add_handler(MessageHandler(filters.PHOTO, self.handle_photo_message))

    async def _check_admin(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
        if not is_admin(update.effective_chat.id):
            await update.message.reply_text("Üzgünüm, bu botu sadece admin kullanabilir.")
            return False
        return True

    async def _get_project_id(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> str | None:
        if not project_manager.active_project_id:
            await update.message.reply_text("Lütfen önce bir proje seçin veya oluşturun. /newproject [isim] veya /switch [proje]")
            return None
        return project_manager.active_project_id

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        await update.message.reply_text("Merhaba! Ben Protrader698'in kişisel AI kod agentiyim. Size nasıl yardımcı olabilirim?")

    async def new_project(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        if not context.args:
            await update.message.reply_text("Lütfen bir proje adı belirtin. Örn: /newproject BenimProjem")
            return
        project_name = " ".join(context.args)
        try:
            project = await project_manager.create_project(project_name, f"{project_name} için yeni proje")
            await update.message.reply_text(f"\'{project['name']}\' projesi oluşturuldu ve aktif hale getirildi.")
        except Exception as e:
            await update.message.reply_text(f"Proje oluşturulurken bir hata oluştu: {str(e)}")

    async def list_projects(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        try:
            projects = await project_manager.list_projects()
            if not projects:
                await update.message.reply_text("Henüz bir proje bulunmuyor. /newproject [isim] ile yeni bir proje oluşturabilirsiniz.")
                return
            
            project_list_text = "Mevcut Projeler:\n"
            for p in projects:
                status = "(Aktif)" if p["id"] == project_manager.active_project_id else ""
                project_list_text += f"- {p['name']} (ID: {p['id']}) {status}\n"
            await update.message.reply_text(project_list_text)
        except Exception as e:
            await update.message.reply_text(f"Projeler listelenirken bir hata oluştu: {str(e)}")

    async def switch_project(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        if not context.args:
            await update.message.reply_text("Lütfen geçmek istediğiniz projenin adını veya ID'sini belirtin. Örn: /switch BenimProjem")
            return
        project_identifier = " ".join(context.args)
        try:
            project = await project_manager.switch_project(project_identifier)
            if project:
                await update.message.reply_text(f"Proje \'{project['name']}\' olarak değiştirildi.")
            else:
                await update.message.reply_text(f"\'{project_identifier}\' adında veya ID'sinde bir proje bulunamadı.")
        except Exception as e:
            await update.message.reply_text(f"Proje değiştirilirken bir hata oluştu: {str(e)}")

    async def set_secret(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        project_id = await self._get_project_id(update, context)
        if not project_id: return

        if len(context.args) < 2:
            await update.message.reply_text("Lütfen secret anahtarını ve değerini belirtin. Örn: /secret API_KEY abc123def456")
            return
        key_name = context.args[0]
        value = " ".join(context.args[1:])
        try:
            await project_manager.save_secret(project_id, key_name, value)
            await update.message.reply_text(f"\'{key_name}\' secret'ı aktif projeye kaydedildi.")
        except Exception as e:
            await update.message.reply_text(f"Secret kaydedilirken bir hata oluştu: {str(e)}")

    async def list_secrets(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        project_id = await self._get_project_id(update, context)
        if not project_id: return

        try:
            secrets = await project_manager.get_secrets(project_id)
            if not secrets:
                await update.message.reply_text("Aktif projede kayıtlı secret bulunmuyor.")
                return
            
            secret_list_text = "Aktif Proje Secret'ları:\n"
            for s in secrets:
                secret_list_text += f"- {s['key_name']}\n"
            await update.message.reply_text(secret_list_text)
        except Exception as e:
            await update.message.reply_text(f"Secret'lar listelenirken bir hata oluştu: {str(e)}")

    async def clear_history(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        project_id = await self._get_project_id(update, context)
        if not project_id: return
        await update.message.reply_text("Konuşma geçmişi temizlendi (WIP).")

    async def add_task(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        project_id = await self._get_project_id(update, context)
        if not project_id: return
        if not context.args:
            await update.message.reply_text("Lütfen bir görev açıklaması belirtin. Örn: /task Yeni özelliği implement et")
            return
        description = " ".join(context.args)
        try:
            task = await project_manager.add_task(project_id, description)
            await update.message.reply_text(f"Görev \'{task['description']}\' eklendi (ID: {task['id']}).")
        except Exception as e:
            await update.message.reply_text(f"Görev eklenirken bir hata oluştu: {str(e)}")

    async def list_tasks(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        project_id = await self._get_project_id(update, context)
        if not project_id: return
        try:
            tasks = await project_manager.list_tasks(project_id)
            if not tasks:
                await update.message.reply_text("Aktif projede bekleyen veya bugüne ait görev bulunmuyor.")
                return
            
            task_list_text = "Mevcut Görevler:\n"
            for i, t in enumerate(tasks):
                status = f" (Durum: {t['status']})" if t['status'] != 'pending' else ''
                task_list_text += f"{i+1}. {t['description']} (ID: {t['id']}){status}\n"
            await update.message.reply_text(task_list_text)
        except Exception as e:
            await update.message.reply_text(f"Görevler listelenirken bir hata oluştu: {str(e)}")

    async def complete_task(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        project_id = await self._get_project_id(update, context)
        if not project_id: return
        if not context.args:
            await update.message.reply_text("Lütfen tamamlanacak görevin ID'sini veya numarasını belirtin. Örn: /done 1 veya /done <task_id>")
            return
        task_identifier = context.args[0]
        try:
            task = await project_manager.complete_task(project_id, task_identifier)
            if task:
                await update.message.reply_text(f"Görev \'{task['description']}\' tamamlandı.")
            else:
                await update.message.reply_text(f"\'{task_identifier}\' ID'sinde veya numarasında bir görev bulunamadı veya tamamlanamadı.")
        except Exception as e:
            await update.message.reply_text(f"Görev tamamlanırken bir hata oluştu: {str(e)}")

    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        help_text = (
            "🤖 AI Code Agent Komutları:\n\n"
            "📁 Proje Yönetimi:\n"
            "/start - Botu başlatır\n"
            "/newproject [isim] - Yeni proje oluşturur\n"
            "/projects - Mevcut projeleri listeler\n"
            "/switch [proje] - Aktif projeyi değiştirir\n\n"
            "🔐 Gizlilik:\n"
            "/secret [anahtar] [değer] - Secret kaydeder\n"
            "/secrets - Secret anahtarlarını listeler\n\n"
            "📝 Görevler:\n"
            "/task [açıklama] - Yeni görev ekler\n"
            "/tasks - Görevleri listeler\n"
            "/done [id] - Görevi tamamlar\n\n"
            "🧠 Öğrenme:\n"
            "/learn [bilgi] - Yeni bir şey öğren\n"
            "/learned - Öğrenilenleri listele\n"
            "/remember [arama] - Öğrenilenlerde ara\n\n"
            "🗑️ Diğer:\n"
            "/clear - Geçmişi temizler\n"
            "/help - Bu yardım mesajı\n\n"
            "💡 Ayrıca normal mesaj olarak sorunuzu sorabilirsiniz!"
        )
        await update.message.reply_text(help_text)

    async def learn_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Kullanıcının öğrendiği bir bilgiyi kaydeder."""
        if not await self._check_admin(update, context): return
        project_id = await self._get_project_id(update, context)
        if not project_id: return
        
        if not context.args:
            await update.message.reply_text(
                "📝 Öğrenmek istediğiniz bilgiyi girin.\n"
                "Örn: /learn Flask'da JWT authentication nasıl yapılır"
            )
            return
        
        learning_content = " ".join(context.args)
        
        # Öğrenme bilgisini kaydet
        await memory_manager.save_important_info(
            project_id=project_id,
            info_type="learning",
            content=learning_content,
            tags=["manual_learn"]
        )
        
        await update.message.reply_text(
            f"✅ Kaydedildi!\n\n"
            f"Öğrendiğim: \"{learning_content}\"\n\n"
            f"Bu bilgiyi gelecekte hatırlayacağım."
        )

    async def list_learned(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Öğrenilen tüm bilgileri listeler."""
        if not await self._check_admin(update, context): return
        project_id = await self._get_project_id(update, context)
        if not project_id: return
        
        learned = await memory_manager.get_important_info(project_id, info_type="learning")
        
        if not learned:
            await update.message.reply_text(
                "📭 Henüz öğrenilen bir bilgi yok.\n"
                "/learn [bilgi] ile yeni şeyler öğretebilirsiniz."
            )
            return
        
        text = f"📚 Öğrenilen Bilgiler ({len(learned)} adet):\n\n"
        for i, item in enumerate(learned[:10], 1):  # Max 10 göster
            text += f"{i}. {item['content']}\n"
            if item.get('tags'):
                text += f"   🏷️ {', '.join(item['tags'])}\n"
            text += "\n"
        
        if len(learned) > 10:
            text += f"...ve {len(learned) - 10} bilgi daha."
        
        await self._send_long_message(update, text)

    async def remember_info(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Öğrenilen bilgilerde arama yapar."""
        if not await self._check_admin(update, context): return
        project_id = await self._get_project_id(update, context)
        if not project_id: return
        
        if not context.args:
            await update.message.reply_text(
                "🔍 Aramak istediğiniz kelimeyi girin.\n"
                "Örn: /remember JWT"
            )
            return
        
        query = " ".join(context.args)
        results = await memory_manager.search_learned(project_id, query)
        
        if not results:
            await update.message.reply_text(
                f"🔍 \"{query}\" ile ilgili öğrenilmiş bilgi bulunamadı."
            )
            return
        
        text = f"🔍 \"{query}\" ile ilgili bulunanlar:\n\n"
        for i, item in enumerate(results, 1):
            text += f"{i}. {item['content']}\n\n"
        
        await self._send_long_message(update, text)

    async def _execute_tool_call(self, project_id: str, tool_call: dict) -> str:
        function_name = tool_call["name"]
        function_args = tool_call["args"]

        # Add project_id to relevant tool calls
        if function_name.startswith("github_") or function_name in ["save_secret", "get_secret", "create_project", "switch_project"]:
            function_args["project_id"] = project_id

        # verify_code_features ve verify_dependencies için kod parametresi düzeltmesi
        if function_name in ["verify_code_features", "verify_dependencies"]:
            # Bu tool'lar doğrudan kod alır, project_id'ye ihtiyaç duymaz
            pass

        if hasattr(self.agent_tools, function_name):
            tool_func = getattr(self.agent_tools, function_name)
            try:
                result = await tool_func(**function_args)
                return str(result)
            except Exception as e:
                return f"⚠️ Tool '{function_name}' çalıştırılırken hata: {str(e)}"
        else:
            return f"❌ Bilinmeyen tool: {function_name}"

    async def handle_text_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        project_id = await self._get_project_id(update, context)
        if not project_id: return

        user_message = update.message.text
        masked_message, found_secrets = detect_and_mask_secrets(user_message)

        if found_secrets:
            await update.message.reply_text(
                "Mesajınızda hassas veriler tespit ettim. "
                "Güvenliğiniz için bu verileri secret olarak kaydetmenizi öneririm. "
                "Hangi proje için kaydetmek istersiniz? (Örn: /secret GITHUB_TOKEN <değer>)"
            )
            await update.message.reply_text("Bu mesajı Telegram'dan silmenizi tavsiye ederim.")
            await memory_manager.save_message(project_id, "user", masked_message)
        else:
            await memory_manager.save_message(project_id, "user", user_message)

        # Önceki mesajları al
        messages = await memory_manager.get_messages(project_id, limit=20)
        summary = await memory_manager.get_latest_summary(project_id)

        llm_messages = []
        if summary:
            llm_messages.append({"role": "system", "content": f"Konuşmanın özeti: {summary}"})
        
        for msg in reversed(messages):
            llm_messages.append({"role": msg["role"], "content": msg["content"]})

        # LLM'den yanıt al
        response_type, response_content = await llm_manager.generate_response(llm_messages, project_id)

        if response_type == "text_response":
            await self._send_long_message(update, response_content)
            await memory_manager.save_message(project_id, "assistant", response_content)
        elif response_type == "tool_call":
            tool_call = response_content
            await update.message.reply_text(f"🔧 Tool çalıştırılıyor: {tool_call['name']}...")
            tool_output = await self._execute_tool_call(project_id, tool_call)
            
            # Tool çıktısını kullanıcıya göster (opsiyonel, debug için iyi)
            # await update.message.reply_text(f"Tool çıktısı: {tool_output}")
            
            # Tool sonucunu LLM'e geri gönder
            llm_messages.append({"role": "assistant", "tool_calls": [{"id": tool_call["id"], "type": "function", "function": {"name": tool_call["name"], "arguments": json.dumps(tool_call["args"])}}]})
            llm_messages.append({"role": "tool", "tool_call_id": tool_call["id"], "name": tool_call["name"], "content": tool_output})
            
            final_type, final_content = await llm_manager.generate_response(llm_messages, project_id)
            if final_type == "text_response":
                await self._send_long_message(update, final_content)
                await memory_manager.save_message(project_id, "assistant", final_content)
            else:
                await self._send_long_message(update, f"Hata: {final_content}")
        else: # error
            await update.message.reply_text(f"❌ Hata: {response_content}")

        # Her 20 mesajda bir özetleme yap
        if len(messages) >= 20:
            await memory_manager.summarize_messages(project_id, messages)

    async def handle_photo_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self._check_admin(update, context): return
        project_id = await self._get_project_id(update, context)
        if not project_id: return

        photo_file = await update.message.photo[-1].get_file()
        image_url = photo_file.file_path
        user_message_caption = update.message.caption or "Bu görseli analiz et."

        await update.message.reply_text("🖼️ Görsel analiz ediliyor...")
        await memory_manager.save_message(project_id, "user", f"[GÖRSEL] {user_message_caption}")

        try:
            ai_response = await llm_manager.generate_vision_response(user_message_caption, image_url, project_id)
            await update.message.reply_text(ai_response)
            await memory_manager.save_message(project_id, "assistant", ai_response)
        except Exception as e:
            await update.message.reply_text(f"❌ Görsel analizi sırasında hata: {str(e)}")

    def run(self):
        self.application.run_polling(allowed_updates=Update.ALL_TYPES)
