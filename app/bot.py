"""Telegram bot.   Run:  python -m app.bot"""
import asyncio
import logging
import os

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

from app.agent import chat
from app.search import get_model

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

WELCOME = (
    "Hi! I'm JobSense. Tell me what job you want in plain words, for example:\n"
    "\"python backend roles in Pune, no sales\"\n"
    "I'll remember your preferences and find matching jobs."
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(WELCOME)


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    # chat() is blocking (database + LLM calls), so run it in a worker thread.
    reply = await asyncio.to_thread(chat, update.effective_user.id, update.message.text)
    await update.message.reply_text(reply)


def main() -> None:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    get_model()  # load the embedding model now so the first message isn't slow
    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
    print("Bot is running. Press Ctrl+C to stop.")
    app.run_polling()


if __name__ == "__main__":
    main()
