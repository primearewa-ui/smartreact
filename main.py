import os
import asyncio
import json
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Logging setup
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Get bot token from environment
BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable not set, you idiot.")

# Global reaction count (default: 1)
reaction_count = 1
# Store per-chat reaction counts
chat_reactions = {}

# File for persistence (optional)
DATA_FILE = "reaction_data.json"

def load_data():
    """Load reaction data from file"""
    global chat_reactions
    try:
        with open(DATA_FILE, 'r') as f:
            chat_reactions = json.load(f)
    except:
        chat_reactions = {}

def save_data():
    """Save reaction data to file"""
    try:
        with open(DATA_FILE, 'w') as f:
            json.dump(chat_reactions, f)
    except:
        pass

# Load existing data
load_data()

# Command: /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a message when the command /start is issued."""
    await update.message.reply_text(
        "🤖 Bot is alive, you pathetic piece of shit!\n\n"
        "Commands:\n"
        "/setreactions <number> - Set reaction count (1-10)\n"
        "/status - Check bot status\n"
        "/help - Show this help"
    )

# Command: /help
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a message when the command /help is issued."""
    await update.message.reply_text(
        "📚 Available Commands:\n\n"
        "/setreactions <number> - Set how many reactions the bot gives (1-10)\n"
        "/status - Check current settings\n"
        "/help - Show this help\n\n"
        "The bot will automatically react to all messages in groups with 👍"
    )

# Command: /setreactions
async def set_reactions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Set the number of reactions."""
    global chat_reactions
    
    chat_id = str(update.effective_chat.id)
    
    try:
        # Get the number from the command
        count = int(context.args[0])
        
        # Validate range
        if count < 1 or count > 10:
            await update.message.reply_text("❌ Choose a number between 1 and 10, you dumb fuck.")
            return
        
        # Save for this specific chat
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
    """Check bot status."""
    chat_id = str(update.effective_chat.id)
    current_count = chat_reactions.get(chat_id, 1)
    
    await update.message.reply_text(
        f"📊 Bot Status:\n\n"
        f"✅ Bot is running\n"
        f"👥 Current chat reactions: {current_count}\n"
        f"⚙️ Use /setreactions <number> to change"
    )

# Function to react to messages
async def react_to_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """React to messages in groups."""
    global chat_reactions
    
    # Only react in groups
    if update.message.chat.type not in ["group", "supergroup"]:
        return
    
    # Don't react to bot commands
    if update.message.text and update.message.text.startswith("/"):
        return
    
    # Don't react to our own messages
    if update.message.from_user and update.message.from_user.is_bot:
        return
    
    chat_id = str(update.effective_chat.id)
    count = chat_reactions.get(chat_id, 1)  # Default to 1 if not set
    
    try:
        # React with 👍 multiple times
        for i in range(count):
            try:
                await update.message.set_reaction(
                    reaction=[{"type": "emoji", "emoji": "👍"}]
                )
                logger.info(f"Reacted to message {update.message.message_id} in chat {chat_id} (reaction {i+1}/{count})")
                
                # Small delay between reactions
                if i < count - 1:
                    await asyncio.sleep(0.5)
                    
            except Exception as e:
                logger.error(f"Reaction error: {e}")
                break
                
    except Exception as e:
        logger.error(f"Failed to react: {e}")

# Error handler
async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log errors."""
    logger.error(f"Update {update} caused error {context.error}")

def main():
    """Start the bot."""
    # Create the Application
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Add command handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("setreactions", set_reactions))
    application.add_handler(CommandHandler("status", status))
    
    # Add message handler for reactions
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, react_to_message))
    
    # Add error handler
    application.add_error_handler(error_handler)
    
    # Start the bot
    logger.info("Bot started, you magnificent bastard!")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
