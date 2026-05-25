import asyncio
import logging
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
            if config.ADMIN_ID:
                await bot.send_document(
                    config.ADMIN_ID,
                    config.DB_PATH,
                    caption=f"📂 Database Backup\n⏰ {logging.Formatter('%Y-%m-%d %H:%M:%S').format(logging.LogRecord('','','','','','',''))}"
                )
                logger.info("Backup sent to admin.")
        except Exception as e:
            logger.error(f"Backup failed: {e}")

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
    
    logger.info("Bot and User Client started.")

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
