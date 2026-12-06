"""Telegram bot with 👍/👎 feedback buttons.   Run:  python -m app.bot"""
import asyncio
import logging
import os

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters,
)

from app import db
from app.agent import chat_with_jobs
from app.search import get_model

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("jobsense.bot")

WELCOME = (
    "Hi! I'm JobSense. Tell me what job you want in plain words, for example:\n"
    "\"python backend roles in Pune, no sales\"\n"
    "I'll remember your preferences, find matching jobs, and learn from your 👍 / 👎."
)


def feedback_keyboard(jobs: list[dict]) -> InlineKeyboardMarkup | None:
    if not jobs:
        return None
    rows = []
    for j in jobs:
        label = j["title"][:18]
        rows.append([
            InlineKeyboardButton(f"👍 {label}", callback_data=f"fb:{j['id']}:1"),
            InlineKeyboardButton(f"👎 {label}", callback_data=f"fb:{j['id']}:-1"),
        ])
    return InlineKeyboardMarkup(rows)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(WELCOME)


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    # chat_with_jobs() is blocking (database + LLM calls), so run it in a worker thread.
    reply, jobs = await asyncio.to_thread(chat_with_jobs, update.effective_user.id, update.message.text)
    await update.message.reply_text(reply, reply_markup=feedback_keyboard(jobs))


async def on_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        _, job_id, rating = query.data.split(":")
        job_id, rating = int(job_id), int(rating)
        user_id = await asyncio.to_thread(db.get_or_create_user, query.from_user.id)
        await asyncio.to_thread(db.save_feedback, user_id, job_id, rating)
    except Exception:
        log.exception("feedback failed")
        await query.answer("Sorry, I couldn't save that.")
        return
    await query.answer("Thanks, noted 👍" if rating == 1 else "Got it, I won't show that one again 👎")
    # Remove the buttons for the job that was just rated; keep the others.
    remaining = [r for r in query.message.reply_markup.inline_keyboard
                 if not r[0].callback_data.startswith(f"fb:{job_id}:")]
    await query.edit_message_reply_markup(InlineKeyboardMarkup(remaining) if remaining else None)


def main() -> None:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    get_model()  # load the embedding model now so the first message isn't slow
    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(on_feedback, pattern=r"^fb:"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
    print("Bot is running. Press Ctrl+C to stop.")
    app.run_polling()


if __name__ == "__main__":
    main()
