"""
Telegram AI Kod Ajanı - Ana Uygulama
FastAPI + python-telegram-bot webhook entegrasyonu.
Render Web Service üzerinde çalışır.
"""
import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
import uvicorn

from telegram import Update
from telegram_bot import create_bot_application
from memory import init_database
from learning import init_learning_tables
from task_manager import init_task_tables
from config import PORT, TELEGRAM_BOT_TOKEN

# Logging yapılandırması
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Global bot application
bot_app = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Uygulama yaşam döngüsü yönetimi."""
    global bot_app

    # Startup
    logger.info("🚀 Telegram AI Kod Ajanı başlatılıyor...")

    # Veritabanını başlat
    init_database()
    init_learning_tables()
    init_task_tables()
    logger.info("✅ Veritabanı hazır.")

    # Bot uygulamasını oluştur
    bot_app = create_bot_application()
    await bot_app.initialize()
    await bot_app.start()

    # Webhook ayarla (Render URL'si)
    render_url = os.getenv("RENDER_EXTERNAL_URL", "")
    if render_url:
        webhook_url = f"{render_url}/webhook"
        await bot_app.bot.set_webhook(url=webhook_url)
        logger.info(f"✅ Webhook ayarlandı: {webhook_url}")
    else:
        logger.warning("⚠️ RENDER_EXTERNAL_URL tanımlı değil. Webhook ayarlanamadı.")
        # Polling modunda başlat (geliştirme için)
        logger.info("📡 Polling modu başlatılıyor...")

    logger.info("✅ Bot hazır ve çalışıyor!")

    yield

    # Shutdown
    logger.info("🛑 Bot kapatılıyor...")
    if bot_app:
        await bot_app.stop()
        await bot_app.shutdown()


# FastAPI uygulaması
app = FastAPI(
    title="Telegram AI Kod Ajanı",
    description="Otonom AI Kod Ajanı - Telegram Bot API",
    version="1.0.0",
    lifespan=lifespan,
)


# ==================== ENDPOINTS ====================

@app.get("/")
async def root():
    """Ana sayfa."""
    return {
        "status": "active",
        "service": "Telegram AI Kod Ajanı",
        "version": "1.0.0",
        "endpoints": ["/health", "/ping", "/webhook"],
    }


@app.get("/health")
async def health_check():
    """
    Sağlık kontrolü endpoint'i.
    UptimeRobot / Cron-job ile uyandırma için kullanılır.
    """
    return JSONResponse(
        content={
            "status": "healthy",
            "service": "telegram-ai-code-agent",
            "bot_active": bot_app is not None,
        },
        status_code=200,
    )


@app.get("/ping")
async def ping():
    """Basit ping endpoint'i - Uptime monitoring için."""
    return {"pong": True}


@app.post("/webhook")
async def webhook(request: Request):
    """
    Telegram webhook endpoint'i.
    Telegram'dan gelen güncellemeleri işler.
    """
    global bot_app

    if not bot_app:
        return Response(status_code=503, content="Bot henüz hazır değil")

    try:
        data = await request.json()
        update = Update.de_json(data, bot_app.bot)
        await bot_app.process_update(update)
        return Response(status_code=200)
    except Exception as e:
        logger.error(f"Webhook hatası: {e}")
        return Response(status_code=500, content=str(e))


# ==================== POLLING MODU (Geliştirme) ====================

async def run_polling():
    """Geliştirme ortamı için polling modu."""
    init_database()
    application = create_bot_application()

    logger.info("📡 Polling modu başlatıldı...")
    await application.initialize()
    await application.start()
    await application.updater.start_polling(drop_pending_updates=True)

    # Sonsuza kadar çalış
    try:
        while True:
            await asyncio.sleep(1)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot durduruluyor...")
        await application.updater.stop()
        await application.stop()
        await application.shutdown()


# ==================== ENTRY POINT ====================

if __name__ == "__main__":
    # Eğer RENDER_EXTERNAL_URL yoksa polling modunda çalış (geliştirme)
    if not os.getenv("RENDER_EXTERNAL_URL"):
        logger.info("Geliştirme modu - Polling başlatılıyor...")
        asyncio.run(run_polling())
    else:
        # Production - Uvicorn ile çalış
        uvicorn.run(
            "main:app",
            host="0.0.0.0",
            port=PORT,
            log_level="info",
        )
