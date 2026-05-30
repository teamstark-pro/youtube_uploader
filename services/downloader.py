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
        
        try:
            # chat_id is "me" for the user_client to download its own message
            message = await self.user_client.get_messages(chat_id, message_id)
            
            print(f"DEBUG: Downloader looking at message {message_id} in {chat_id}")
            if not message:
                print("DEBUG: Message is None")
                return None
            
            # Check for media in various attributes
            media = message.video or message.document or message.animation or message.audio
            
            if not media:
                print(f"DEBUG: No media found in message {message_id}. Message text: {message.text}")
                return None
            
            print(f"DEBUG: Found media: {type(media).__name__}. Starting download...")
            file_path = await self.user_client.download_media(
                message,
                file_name=config.DOWNLOAD_DIR + "/",
                progress=progress_callback
            )
            
            return file_path
        except Exception as e:
            print(f"Download Error: {e}")
            raise e

# Note: The actual instance will be created in main.py once the client is started.
