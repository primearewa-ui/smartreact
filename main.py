import os
import asyncio
import json
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN not set!")

# Store reaction counts per chat
chat_reactions = {}

# Load saved data
try:
    with open("reaction_data.json", "r") as f:
        chat_reactions = json.load(f)
except:
    pass

# /start command
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 Bot is working!\n\n"
        "Commands:\n"
        "/setreactions <number> - Set reaction count (1-10)\n"
        "/status - Check bot status"
    )

# /setreactions command
async def set_reactions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    
    try:
        count = int(context.args[0])
        if count < 1 or count > 10:
            await update.message.reply_text("❌ Use a number between 1-10")
            return
        
        chat_reactions[chat_id] = count
        
        # Save
        with open("reaction_data.json", "w") as f:
            json.dump(chat_reactions, f)
        
        await update.message.reply_text(f"✅ Reactions set to {count}")
        logger.info(f"Chat {chat_id} set reactions to {count}")
        
    except (IndexError, ValueError):
        await update.message.reply_text("Usage: /setreactions <number>")

# /status command
async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    count = chat_reactions.get(chat_id, 1)
    
    # Check admin status
    try:
        bot_member = await context.bot.get_chat_member(chat_id, context.bot.id)
        is_admin = bot_member.status in ["administrator", "creator"]
    except:
        is_admin = False
    
    await update.message.reply_text(
        f"📊 Status:\n"
        f"Reactions: {count}\n"
        f"Bot Admin: {is_admin}\n"
        f"Chat Type: {update.effective_chat.type}"
    )

# React to messages
async def react_to_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # DEBUG - Always log
    logger.info(f"📩 Message received in {update.effective_chat.type}")
    logger.info(f"📝 Text: {update.message.text}")
    
    # Only in groups
    if update.effective_chat.type not in ["group", "supergroup"]:
        logger.info("❌ Not a group, skipping")
        return
    
    # Skip commands
    if update.message.text and update.message.text.startswith("/"):
        logger.info("❌ Command, skipping")
        return
    
    # Skip bot messages
    if update.message.from_user and update.message.from_user.is_bot:
        logger.info("❌ Bot message, skipping")
        return
    
    chat_id = str(update.effective_chat.id)
    count = chat_reactions.get(chat_id, 1)
    
    logger.info(f"🎯 Reacting {count} times in {chat_id}")
    
    for i in range(count):
        try:
            # CORRECT METHOD for python-telegram-bot v20.7+
            await update.message.set_reaction(
                reaction=[{"type": "emoji", "emoji": "👍"}]
            )
            logger.info(f"✅ Reacted (attempt {i+1})")
            
        except Exception as e:
            logger.error(f"❌ Failed: {e}")
            
            # Alternative method
            try:
                await context.bot.set_message_reaction(
                    chat_id=update.message.chat_id,
                    message_id=update.message.message_id,
                    reaction=[{"type": "emoji", "emoji": "👍"}]
                )
                logger.info(f"✅ Reacted via bot (attempt {i+1})")
            except Exception as e2:
                logger.error(f"❌ Alternative failed: {e2}")
                break
        
        if i < count - 1:
            await asyncio.sleep(0.5)

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    
    # Handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("setreactions", set_reactions))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, react_to_message))
    
    logger.info("🚀 Bot starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)

if __name__ == "__main__":
    main()
