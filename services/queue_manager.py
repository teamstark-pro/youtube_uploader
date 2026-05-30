import asyncio
import os
import logging
from services.downloader import Downloader
from services.youtube import yt_service
from database.db_manager import db
from pyrogram import Client

logger = logging.getLogger(__name__)

class QueueManager:
    def __init__(self, bot: Client, downloader: Downloader):
        self.bot = bot
        self.downloader = downloader
        self.queue = asyncio.Queue()
        self.is_running = True

    async def add_task(self, user_id, chat_id, message_id, metadata):
        await self.queue.put({
            "user_id": user_id,
            "chat_id": chat_id,
            "message_id": message_id,
            "metadata": metadata
        })

    async def worker(self):
        while self.is_running:
            task = await self.queue.get()
            try:
                await self.process_task(task)
            except Exception as e:
                logger.error(f"Error processing task: {e}")
                await self.bot.send_message(task["user_id"], f"❌ Error: {str(e)}")
            finally:
                self.queue.task_done()

    async def process_task(self, task):
        user_id = task["user_id"]
        chat_id = task["chat_id"]
        message_id = task["message_id"]
        meta = task["metadata"]

        status_msg = await self.bot.send_message(user_id, "⏳ Starting download...")

        # 1. Download
        async def dl_progress(current, total):
            try:
                percent = current * 100 / total
                if int(percent) % 10 == 0:
                    await status_msg.edit_text(f"⏳ Downloading: {percent:.1f}%")
            except: pass

        try:
            file_path = await self.downloader.download(chat_id, message_id, dl_progress)
        except Exception as e:
            await status_msg.edit_text(f"❌ Failed to download file.\nError: {str(e)}")
            return
        
        if not file_path:
            await status_msg.edit_text("❌ Failed to download file. Message might not contain a valid video.")
            return

        await status_msg.edit_text("⏳ Uploading to YouTube...")

        # 2. Upload
        def ul_progress(percent):
            # This is called synchronously from yt_service
            # We need to be careful with async here, but for now just log or try to update msg
            pass

        try:
            response = await yt_service.upload_video(
                user_id,
                file_path,
                meta["title"],
                meta["description"],
                meta.get("privacy", "private"),
                meta.get("playlist_id")
            )
            
            video_id = response.get("id")
            url = f"https://youtu.be/{video_id}"
            await status_msg.edit_text(f"✅ Successfully uploaded!\n\nLink: {url}")
            
            # Update user stats
            user = db.get_user(user_id)
            db.update_user(user_id, used_today=user["used_today"] + 1)
            
        finally:
            # 3. Cleanup
            if os.path.exists(file_path):
                os.remove(file_path)

    def stop(self):
        self.is_running = False
