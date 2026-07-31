import os
import logging
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Retrieve bot token from environment variable
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Global state for matchmaking
waiting_queue = set()
active_pairs = {}  # Map user_id -> partner_id


def get_main_keyboard():
    """Generates the interactive custom keyboard."""
    keyboard = [
        ["🔍 Find Partner", "❌ Leave Chat"],
        ["⏭️ Next Partner"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles the /start command."""
    user_id = update.effective_user.id
    welcome_text = (
        "👋 **Welcome to AddisAnon Chat Bot!**\n\n"
        "Connect and chat anonymously with random strangers.\n\n"
        "**Commands:**\n"
        "• 🔍 **Find Partner** (/find) - Start searching for a match\n"
        "• ❌ **Leave Chat** (/leave) - End current conversation\n"
        "• ⏭️ **Next Partner** (/next) - Skip to someone new\n"
    )
    await update.message.reply_text(
        welcome_text,
        parse_mode="Markdown",
        reply_markup=get_main_keyboard()
    )


async def find_partner(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles matchmaking queue and pairing."""
    user_id = update.effective_user.id

    if user_id in active_pairs:
        await update.message.reply_text("⚠️ You are already in a chat! Click '❌ Leave Chat' first or '⏭️ Next Partner'.")
        return

    if user_id in waiting_queue:
        await update.message.reply_text("⏳ You are already in the waiting queue. Please wait...")
        return

    if waiting_queue:
        # Match with a waiting user
        partner_id = waiting_queue.pop()
        active_pairs[user_id] = partner_id
        active_pairs[partner_id] = user_id

        await context.bot.send_message(
            chat_id=user_id,
            text="🎉 **Partner found! Say hello!**\n\n_(Use /leave to disconnect or /next for a new chat)_",
            parse_mode="Markdown"
        )
        await context.bot.send_message(
            chat_id=partner_id,
            text="🎉 **Partner found! Say hello!**\n\n_(Use /leave to disconnect or /next for a new chat)_",
            parse_mode="Markdown"
        )
    else:
        # Add to waiting queue
        waiting_queue.add(user_id)
        await update.message.reply_text("🔎 **Searching for a partner...**\nStay tuned, we'll connect you shortly.")


async def leave_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles leaving a chat or queue."""
    user_id = update.effective_user.id

    if user_id in waiting_queue:
        waiting_queue.remove(user_id)
        await update.message.reply_text("❌ Removed from the search queue.")
        return

    if user_id in active_pairs:
        partner_id = active_pairs.pop(user_id, None)
        if partner_id:
            active_pairs.pop(partner_id, None)
            await context.bot.send_message(
                chat_id=partner_id,
                text="🚪 **Your partner left the chat.**\nClick '🔍 Find Partner' to chat with someone else."
            )
        await update.message.reply_text("❌ **You left the chat.**\nClick '🔍 Find Partner' to start again.")
        return

    await update.message.reply_text("ℹ️ You are not currently in a chat or searching.")


async def next_partner(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Leaves current chat if active and immediately searches for a new match."""
    user_id = update.effective_user.id

    if user_id in waiting_queue:
        waiting_queue.remove(user_id)

    if user_id in active_pairs:
        partner_id = active_pairs.pop(user_id, None)
        if partner_id:
            active_pairs.pop(partner_id, None)
            await context.bot.send_message(
                chat_id=partner_id,
                text="🚪 **Your partner skipped to another chat.**\nClick '🔍 Find Partner' to match with someone new."
            )

    await update.message.reply_text("⏭️ **Searching for a new partner...**")
    await find_partner(update, context)


async def relay_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Relays messages anonymously to the paired partner."""
    user_id = update.effective_user.id

    if user_id not in active_pairs:
        await update.message.reply_text("⚠️ You are not connected to anyone. Click '🔍 Find Partner' to start!")
        return

    partner_id = active_pairs[user_id]

    try:
        # copy_message strips original author and forward metadata for anonymity
        await context.bot.copy_message(
            chat_id=partner_id,
            from_chat_id=user_id,
            message_id=update.message.message_id
        )
    except Exception as e:
        logger.error(f"Error copying message from {user_id} to {partner_id}: {e}")
        await update.message.reply_text("❌ Failed to deliver message. Partner may have blocked the bot.")


def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable not set.")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("find", find_partner))
    app.add_handler(CommandHandler("leave", leave_chat))
    app.add_handler(CommandHandler("next", next_partner))

    app.add_handler(MessageHandler(filters.Regex("^🔍 Find Partner$"), find_partner))
    app.add_handler(MessageHandler(filters.Regex("^❌ Leave Chat$"), leave_chat))
    app.add_handler(MessageHandler(filters.Regex("^⏭️ Next Partner$"), next_partner))

    app.add_handler(MessageHandler(~filters.COMMAND, relay_message))

    print("🤖 AddisAnon Bot is running...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
