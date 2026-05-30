import asyncio
import logging
import pyrogram.utils

# Monkeypatch Pyrogram to support newer, larger Telegram channel IDs
# Telegram expanded the ID range, and older Pyrogram versions have a fixed limit.
pyrogram.utils.MIN_CHANNEL_ID = -100999999999999

from pyrogram import Client, compose
import config
from database.db_manager import db
from services.downloader import Downloader
from services.queue_manager import QueueManager
from handlers.setup import setup_handlers

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def backup_task(bot: Client):
    while True:
        await asyncio.sleep(config.BACKUP_INTERVAL)
        try:
            if config.ADMIN_IDS:
                from datetime import datetime
                now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                for admin_id in config.ADMIN_IDS:
                    try:
                        await bot.send_document(
                            admin_id,
                            config.DB_PATH,
                            caption=f"📂 Database Backup\n⏰ {now}"
                        )
                    except Exception as e:
                        logger.error(f"Failed to send backup to {admin_id}: {e}")
                logger.info("Backup sent to admins.")
        except Exception as e:
            logger.error(f"Backup task error: {e}")

async def main():
    # 1. Initialize Clients
    bot = Client(
        "bot_session",
        api_id=config.API_ID,
        api_hash=config.API_HASH,
        bot_token=config.BOT_TOKEN
    )

    user_app = Client(
        "user_session",
        api_id=config.API_ID,
        api_hash=config.API_HASH,
        session_string=config.SESSION_STRING
    )

    # 2. Initialize Services
    downloader = Downloader(user_app)
    queue_manager = QueueManager(bot, downloader)

    # 3. Setup Handlers
    setup_handlers(bot, queue_manager)

    # 4. Start everything
    await bot.start()
    await user_app.start()
    
    # Get user_app's own info
    me = await user_app.get_me()
    user_app.me_id = me.id
    logger.info(f"Bot and User Client ({me.first_name}: {me.id}) started.")

    # 5. Run background tasks
    asyncio.create_task(queue_manager.worker())
    asyncio.create_task(backup_task(bot))

    # Keep running
    await asyncio.Future()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
