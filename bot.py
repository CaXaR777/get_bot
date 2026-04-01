import os
import asyncio
from threading import Thread
from flask import Flask
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, filters

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
PORT = int(os.getenv("PORT", "10000"))

if not TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN is missing")

if not OWNER_ID:
    raise ValueError("OWNER_ID is missing")

web_app = Flask(__name__)

@web_app.route("/")
def home():
    return "Bot is alive"

def run_web():
    web_app.run(host="0.0.0.0", port=PORT)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    user_id = update.message.from_user.id
    text = update.message.text
    username = update.message.from_user.username or "no_username"
    full_name = update.message.from_user.full_name

    if user_id != OWNER_ID:
        context.bot_data[user_id] = {
            "chat_id": update.message.chat_id,
            "username": username,
            "full_name": full_name,
        }

        await context.bot.send_chat_action(chat_id=OWNER_ID, action=ChatAction.TYPING)
        await context.bot.send_message(
            chat_id=OWNER_ID,
            text=(
                f"📩 New message\n"
                f"Name: {full_name}\n"
                f"Username: @{username}\n"
                f"User ID: {user_id}\n\n"
                f"Message:\n{text}"
            ),
        )

        await update.message.reply_text("🤖 Thanks! Your message was received.")
        return

    reply_target = context.bot_data.get("active_user_id")

    if text.startswith("/reply "):
        parts = text.split(" ", 2)
        if len(parts) < 3:
            await update.message.reply_text("Use: /reply USER_ID your message")
            return

        target_user_id = int(parts[1])
        reply_text = parts[2]

        user_info = context.bot_data.get(target_user_id)
        if not user_info:
            await update.message.reply_text("I don't know this user yet.")
            return

        await context.bot.send_chat_action(chat_id=user_info["chat_id"], action=ChatAction.TYPING)
        await asyncio.sleep(1)
        await context.bot.send_message(chat_id=user_info["chat_id"], text=f"🤖 {reply_text}")
        context.bot_data["active_user_id"] = target_user_id
        await update.message.reply_text("Sent ✅")
        return

    if text.startswith("/set "):
        parts = text.split(" ", 1)
        try:
            target_user_id = int(parts[1])
        except ValueError:
            await update.message.reply_text("Use: /set USER_ID")
            return

        if target_user_id not in context.bot_data:
            await update.message.reply_text("I don't know this user yet.")
            return

        context.bot_data["active_user_id"] = target_user_id
        await update.message.reply_text(f"Active user set to {target_user_id} ✅")
        return

    if text == "/who":
        active = context.bot_data.get("active_user_id")
        if active:
            await update.message.reply_text(f"Current active user: {active}")
        else:
            await update.message.reply_text("No active user selected.")
        return

    if reply_target:
        user_info = context.bot_data.get(reply_target)
        if user_info:
            await context.bot.send_chat_action(chat_id=user_info["chat_id"], action=ChatAction.TYPING)
            await asyncio.sleep(1)
            await context.bot.send_message(chat_id=user_info["chat_id"], text=f"🤖 {text}")
            await update.message.reply_text("Sent ✅")
            return

    await update.message.reply_text(
        "Commands:\n"
        "/set USER_ID — choose active user\n"
        "/reply USER_ID text — reply directly\n"
        "/who — show current active user"
    )

def main():
    Thread(target=run_web, daemon=True).start()

    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(MessageHandler(filters.COMMAND, handle_message))
    app.run_polling()

if __name__ == "__main__":
    main()
