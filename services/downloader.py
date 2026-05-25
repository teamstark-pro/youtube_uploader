import os
import asyncio
from pyrogram import Client
import config

class Downloader:
    def __init__(self, user_client: Client):
        self.user_client = user_client

    async def download(self, chat_id, message_id, progress_callback=None):
        if not os.path.exists(config.DOWNLOAD_DIR):
            os.makedirs(config.DOWNLOAD_DIR)
        
        # We need the message object to download it
        message = await self.user_client.get_messages(chat_id, message_id)
        
        if not message.video and not message.document:
            return None
        
        file_path = await self.user_client.download_media(
            message,
            file_name=config.DOWNLOAD_DIR + "/",
            progress=progress_callback
        )
        
        return file_path

# Note: The actual instance will be created in main.py once the client is started.
