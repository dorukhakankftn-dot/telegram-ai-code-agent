import os
from fastapi import FastAPI, Request, Response, HTTPException
from telegram import Update
from telegram.ext import Application
from src.config import config
from src.telegram_bot import TelegramBot
import asyncio
import uvicorn

# Telegram bot token'ı config'den al
TELEGRAM_BOT_TOKEN = config.TELEGRAM_BOT_TOKEN

# Bot uygulamasını başlat
telegram_bot_instance = TelegramBot(TELEGRAM_BOT_TOKEN)
telegram_application = telegram_bot_instance.application

app = FastAPI()

@app.on_event("startup")
async def startup_event():
    print("Starting up...")
    # Webhook'u ayarla
    webhook_url = os.getenv("WEBHOOK_URL")
    if not webhook_url:
        raise ValueError("WEBHOOK_URL environment variable not set.")
    await telegram_application.bot.set_webhook(url=webhook_url)
    print(f"Webhook set to {webhook_url}")

@app.on_event("shutdown")
async def shutdown_event():
    print("Shutting down...")
    await telegram_application.bot.delete_webhook()
    print("Webhook deleted.")

@app.post("/webhook")
async def webhook_handler(request: Request):
    try:
        update_json = await request.json()
        update = Update.de_json(update_json, telegram_application.bot)
        await telegram_application.process_update(update)
        return Response(status_code=200)
    except Exception as e:
        print(f"Error processing update: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
