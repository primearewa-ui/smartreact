import os
import asyncio
import json
import logging
import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Logging setup
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Get bot token
BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable not set, you idiot.")

# Global reaction count
chat_reactions = {}

# File for persistence
DATA_FILE = "reaction_data.json"

def load_data():
    global chat_reactions
    try:
        with open(DATA_FILE, 'r') as f:
            chat_reactions = json.load(f)
        logger.info(f"Loaded data: {chat_reactions}")
    except:
        chat_reactions = {}
        logger.info("No data file found, starting fresh")

def save_data():
    try:
        with open(DATA_FILE, 'w') as f:
            json.dump(chat_reactions, f)
        logger.info(f"Saved data: {chat_reactions}")
    except Exception as e:
        logger.error(f"Failed to save data: {e}")

load_data()

# KILL ALL WEBHOOKS - This is critical!
def kill_webhooks():
    """Force delete any webhook and clear pending updates"""
    try:
        # Delete webhook
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/deleteWebhook?drop_pending_updates=true"
        response = requests.post(url)
        logger.info(f"Webhook deletion response: {response.json()}")
        
        # Clear pending updates
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates?offset=-1"
        response = requests.post(url)
        logger.info(f"Pending updates cleared: {response.json()}")
        
        # Verify webhook is gone
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/getWebhookInfo"
        response = requests.get(url)
        webhook_info = response.json()
        logger.info(f"Webhook info: {webhook_info}")
        
        if webhook_info.get("result", {}).get("url"):
            logger.error("Webhook STILL exists! Something is wrong.")
        else:
            logger.info("✅ Webhook successfully killed!")
            
    except Exception as e:
        logger.error(f"Failed to kill webhook: {e}")

# Command: /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 Bot is alive, you pathetic piece of shit!\n\n"
        "Commands:\n"
        "/setreactions <number> - Set reaction count (1-10)\n"
        "/status - Check bot status\n"
        "/help - Show this help\n"
        "/killwebhook - Force kill webhook"
    )
    logger.info(f"Start command from {update.effective_user.id}")

# Command: /help
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📚 Available Commands:\n\n"
        "/setreactions <number> - Set how many reactions the bot gives (1-10)\n"
        "/status - Check current settings\n"
        "/killwebhook - Force kill any webhook\n"
        "/help - Show this help\n\n"
        "The bot will automatically react to all messages in groups with 👍"
    )

# Command: /killwebhook
async def kill_webhook_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔫 Killing webhook...")
    kill_webhooks()
    await update.message.reply_text("✅ Webhook killed! Bot will now use polling.")

# Command: /setreactions
async def set_reactions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global chat_reactions
    
    chat_id = str(update.effective_chat.id)
    
    try:
        count = int(context.args[0])
        
        if count < 1 or count > 10:
            await update.message.reply_text("❌ Choose a number between 1 and 10, you dumb fuck.")
            return
        
        chat_reactions[chat_id] = count
        save_data()
        
        await update.message.reply_text(f"✅ Reaction count set to {count} for this chat.")
        logger.info(f"Chat {chat_id} set reactions to {count}")
        
    except (IndexError, ValueError):
        await update.message.reply_text(
            "❌ Usage: /setreactions <number>\n"
            "Example: /setreactions 5"
        )

# Command: /status
async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    current_count = chat_reactions.get(chat_id, 1)
    
    # Check if bot is admin
    try:
        bot_member = await context.bot.get_chat_member(chat_id, context.bot.id)
        is_admin = bot_member.status in ["administrator", "creator"]
    except:
        is_admin = False
    
    # Get webhook info
    try:
        webhook_info = await context.bot.get_webhook_info()
        webhook_url = webhook_info.url or "None"
    except:
        webhook_url = "Error checking"
    
    await update.message.reply_text(
        f"📊 Bot Status:\n\n"
        f"✅ Bot is running\n"
        f"👥 Current chat reactions: {current_count}\n"
        f"👑 Bot is admin: {is_admin}\n"
        f"📝 Chat type: {update.effective_chat.type}\n"
        f"🌐 Webhook URL: {webhook_url}\n"
        f"⚙️ Use /setreactions <number> to change"
    )
    
    logger.info(f"Status check from chat {chat_id}: admin={is_admin}, webhook={webhook_url}")

# Function to react to messages
async def react_to_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global chat_reactions
    
    # Log EVERYTHING
    logger.info(f"📩 Received message: {update.message.text if update.message.text else 'non-text'}")
    logger.info(f"📝 Chat type: {update.message.chat.type}")
    logger.info(f"🆔 Chat ID: {update.message.chat.id}")
    logger.info(f"👤 From user: {update.message.from_user.username if update.message.from_user else 'unknown'}")
    
    # Only react in groups
    if update.message.chat.type not in ["group", "supergroup"]:
        logger.info("❌ Not a group, skipping reaction")
        return
    
    # Don't react to bot commands
    if update.message.text and update.message.text.startswith("/"):
        logger.info("❌ Command detected, skipping reaction")
        return
    
    # Don't react to our own messages
    if update.message.from_user and update.message.from_user.is_bot:
        logger.info("❌ Bot message, skipping reaction")
        return
    
    chat_id = str(update.message.chat.id)
    count = chat_reactions.get(chat_id, 1)
    
    logger.info(f"🎯 Attempting to react {count} times in chat {chat_id}")
    
    try:
        for i in range(count):
            try:
                # Method 1: Using update.message
                await update.message.set_reaction(
                    reaction=[{"type": "emoji", "emoji": "👍"}]
                )
                logger.info(f"✅ Reacted via update.message (attempt {i+1}/{count})")
                
            except Exception as e:
                logger.error(f"❌ Method 1 failed: {e}")
                
                try:
                    # Method 2: Using context.bot
                    await context.bot.set_message_reaction(
                        chat_id=update.message.chat_id,
                        message_id=update.message.message_id,
                        reaction=[{"type": "emoji", "emoji": "👍"}]
                    )
                    logger.info(f"✅ Reacted via context.bot (attempt {i+1}/{count})")
                    
                except Exception as e2:
                    logger.error(f"❌ Method 2 failed: {e2}")
                    
                    try:
                        # Method 3: Direct API call
                        await context.bot.call_method(
                            "setMessageReaction",
                            {
                                "chat_id": update.message.chat_id,
                                "message_id": update.message.message_id,
                                "reaction": [{"type": "emoji", "emoji": "👍"}]
                            }
                        )
                        logger.info(f"✅ Reacted via direct API (attempt {i+1}/{count})")
                        
                    except Exception as e3:
                        logger.error(f"❌ All methods failed: {e3}")
                        break
            
            if i < count - 1:
                await asyncio.sleep(0.5)
                
    except Exception as e:
        logger.error(f"💥 Failed to react: {e}")

# Error handler
async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"💥 Update {update} caused error {context.error}")

def main():
    # KILL WEBHOOKS FIRST!
    kill_webhooks()
    
    # Create the Application
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Add command handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("killwebhook", kill_webhook_command))
    application.add_handler(CommandHandler("setreactions", set_reactions))
    application.add_handler(CommandHandler("status", status))
    
    # Add message handler for reactions
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, react_to_message))
    
    # Add error handler
    application.add_error_handler(error_handler)
    
    # Start the bot
    logger.info("🚀 Bot started with polling!")
    application.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
        poll_interval=1.0
    )

if __name__ == "__main__":
    main()
