from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from database.db_manager import db
from services.youtube import yt_service
import config
import logging

logger = logging.getLogger(__name__)

# Simple state storage
user_states = {}

def setup_handlers(bot: Client, queue_manager):

    @bot.on_message(filters.command("start"))
    async def start_handler(client, message):
        user_id = message.from_user.id
        db.get_user(user_id) # ensure user exists
        await message.reply_text(
            f"Hello {message.from_user.first_name}!\n\n"
            "I can upload videos from Telegram to YouTube.\n"
            "First, use /login to connect your YouTube account."
        )

    @bot.on_message(filters.command("login"))
    async def login_handler(client, message):
        user_id = message.from_user.id
        auth_url = yt_service.get_auth_url(user_id)
        await message.reply_text(
            "Click the link below to authorize your YouTube account, then send the code here:\n\n"
            f"[Authorize here]({auth_url})",
            disable_web_page_preview=True
        )
        user_states[user_id] = {"state": "AWAITING_AUTH_CODE"}

    @bot.on_message(filters.command("help"))
    async def help_handler(client, message):
        user_id = message.from_user.id
        help_text = (
            "Available Commands:\n"
            "/start - Welcome message\n"
            "/login - Connect YouTube account\n"
            "/upload - Enter upload mode to send a video\n"
            "/help - Show this message"
        )
        
        if user_id in config.ADMIN_IDS:
            help_text += (
                "\n\nAdmin Commands:\n"
                "/approve <limit> <user_id> - Set user upload limit\n"
                "/ban <user_id> - Ban a user\n"
                "/broadcast <text> - Send message to all users\n"
                "/backup - Get database file\n"
                "/delete_db - Delete database file\n"
                "/add_db - Upload new database file"
            )
            
        await message.reply_text(help_text)

    @bot.on_message(filters.command("upload"))
    async def upload_command(client, message):
        user_id = message.from_user.id
        user = db.get_user(user_id)
        if not user.get("google_creds"):
            return await message.reply_text("❌ Please /login first.")
        
        user_states[user_id] = {"state": "AWAITING_VIDEO"}
        await message.reply_text("📤 **Upload Mode Active**\n\nPlease send the video file you want to upload to YouTube.")

    # Admin commands
    @bot.on_message(filters.command("approve") & filters.user(config.ADMIN_IDS))
    async def approve_handler(client, message):
        try:
            parts = message.text.split()
            if len(parts) != 3:
                return await message.reply_text("Usage: /approve <limit> <user_id>")
            limit = int(parts[1])
            target_id = parts[2]
            db.set_limit(target_id, limit)
            await message.reply_text(f"✅ Set limit to {limit} for user {target_id}")
            await bot.send_message(target_id, f"🎁 Your daily upload limit has been increased to {limit}!")
        except Exception as e:
            await message.reply_text(f"❌ Error: {e}")

    @bot.on_message(filters.command("ban") & filters.user(config.ADMIN_IDS))
    async def ban_handler(client, message):
        try:
            target_id = message.text.split()[1]
            db.ban_user(target_id)
            await message.reply_text(f"🚫 Banned user {target_id}")
        except: pass

    @bot.on_message(filters.command("broadcast") & filters.user(config.ADMIN_IDS))
    async def broadcast_handler(client, message):
        try:
            msg_text = message.text.split(None, 1)[1]
            count = 0
            for user_id in db.data["users"]:
                try:
                    await bot.send_message(user_id, msg_text)
                    count += 1
                except: pass
            await message.reply_text(f"✅ Broadcasted to {count} users.")
        except Exception as e:
            await message.reply_text(f"❌ Error: {e}")

    @bot.on_message(filters.command("backup") & filters.user(config.ADMIN_IDS))
    async def backup_handler(client, message):
        try:
            await message.reply_document(config.DB_PATH, caption="📂 Database Backup")
        except Exception as e:
            await message.reply_text(f"❌ Backup failed: {e}")

    @bot.on_message(filters.command("delete_db") & filters.user(config.ADMIN_IDS))
    async def delete_db_handler(client, message):
        try:
            import os
            if os.path.exists(config.DB_PATH):
                os.remove(config.DB_PATH)
                db.data = {"users": {}} # Reset in-memory data too
                await message.reply_text("🗑️ Database deleted successfully. The bot will start fresh.")
            else:
                await message.reply_text("❌ Database file not found.")
        except Exception as e:
            await message.reply_text(f"❌ Deletion failed: {e}")

    @bot.on_message(filters.command("add_db") & filters.user(config.ADMIN_IDS))
    async def add_db_command(client, message):
        user_id = message.from_user.id
        user_states[user_id] = {"state": "AWAITING_DB_FILE"}
        await message.reply_text("📂 Please send the `database.json` file now.")

    @bot.on_message(filters.private & filters.incoming)
    async def message_handler(client, message: Message):
        user_id = message.from_user.id
        
        # Ignore messages from other bots or self
        if message.from_user and message.from_user.is_bot:
            return

        user = db.get_user(user_id)
        if user.get("banned"):
            return await message.reply_text("🚫 You are banned from using this bot.")

        state_data = user_states.get(user_id, {})
        state = state_data.get("state")

        if not state:
            return

        # 1. Handle Video in Upload Mode
        is_video = bool(message.video)
        is_doc_video = bool(message.document and message.document.mime_type and message.document.mime_type.startswith("video/"))
        
        if state == "AWAITING_DB_FILE" and message.document:
            if not message.document.file_name.endswith(".json"):
                return await message.reply_text("❌ Please send a `.json` file.")
            
            try:
                await message.download(file_name=config.DB_PATH)
                db.load() # Reload data into memory
                user_states[user_id] = {}
                return await message.reply_text("✅ Database updated successfully!")
            except Exception as e:
                return await message.reply_text(f"❌ Failed to update database: {e}")

        if state == "AWAITING_VIDEO" and (is_video or is_doc_video):
            if user["used_today"] >= user["limit"]:
                user_states[user_id] = {}
                return await message.reply_text(f"❌ You have reached your daily limit of {user['limit']} uploads.")

            if not config.LOG_GROUP_ID:
                return await message.reply_text("❌ `LOG_GROUP_ID` not set in .env. Please configure a private group for media processing.")

            try:
                # Forward video to the LOG GROUP
                # Both Bot and Session Client must be members of this group
                forwarded = await message.forward(config.LOG_GROUP_ID)
                
                user_states[user_id] = {
                    "state": "AWAITING_TITLE",
                    "chat_id": config.LOG_GROUP_ID,
                    "video_message_id": forwarded.id
                }
                print(f"DEBUG: Bot forwarded video to Log Group ({config.LOG_GROUP_ID}). Message ID: {forwarded.id}")
                return await message.reply_text("✅ Video received and logged! Please send the **Title** for YouTube:")
            except Exception as e:
                logger.error(f"Media forwarding to group failed: {e}")
                return await message.reply_text(f"❌ Error processing video: {e}\n\nMake sure the bot is an admin in the Log Group.")

        # 2. Handling auth code
        if state == "AWAITING_AUTH_CODE" and message.text:
            try:
                code = message.text
                if "code=" in code:
                    from urllib.parse import urlparse, parse_qs
                    query = urlparse(code).query
                    params = parse_qs(query)
                    if 'code' in params:
                        code = params['code'][0]
                
                creds_json = yt_service.get_credentials_from_code(user_id, code)
                db.update_user(user_id, google_creds=creds_json)
                await message.reply_text("✅ Successfully logged in! Now you can send videos.")
                user_states[user_id] = {}
            except Exception as e:
                await message.reply_text(f"❌ Authentication failed: {e}")
            return

        # Handling video metadata flow
        if state == "AWAITING_TITLE" and message.text:
            state_data["title"] = message.text
            state_data["state"] = "AWAITING_DESCRIPTION"
            # Keep original video_message_id and chat_id in state_data
            await message.reply_text("Great! Now send the description:")
            return

        if state == "AWAITING_DESCRIPTION" and message.text:
            state_data["description"] = message.text
            state_data["state"] = "AWAITING_PRIVACY"
            # Keep original video_message_id and chat_id in state_data
            
            buttons = [
                [InlineKeyboardButton("Public", callback_data="priv_public")],
                [InlineKeyboardButton("Unlisted", callback_data="priv_unlisted")],
                [InlineKeyboardButton("Private", callback_data="priv_private")]
            ]
            await message.reply_text("Select privacy status:", reply_markup=InlineKeyboardMarkup(buttons))
            return

    @bot.on_callback_query(filters.regex("^priv_"))
    async def privacy_callback(client, callback_query):
        user_id = callback_query.from_user.id
        privacy = callback_query.data.split("_")[1]
        
        state_data = user_states.get(user_id)
        if not state_data or "video_message_id" not in state_data: 
            return await callback_query.answer("Error: Video context lost. Please send the video again.", show_alert=True)
        
        state_data["privacy"] = privacy
        
        # Now ask for playlist
        try:
            playlists = yt_service.get_playlists(user_id)
            if not playlists:
                video_msg_id = state_data["video_message_id"]
                original_chat_id = state_data["chat_id"]
                print(f"DEBUG: Adding task for user {user_id} with video_id {video_msg_id} from chat {original_chat_id}")
                await queue_manager.add_task(
                    user_id, 
                    original_chat_id, 
                    video_msg_id, 
                    {
                        "title": state_data["title"], 
                        "description": state_data["description"],
                        "privacy": state_data["privacy"]
                    }
                )
                await callback_query.message.edit_text("✅ Video added to queue (no playlists found)!")
                user_states[user_id] = {}
            else:
                buttons = []
                for p in playlists[:10]: # Limit to 10 for display
                    buttons.append([InlineKeyboardButton(p["title"], callback_data=f"pl_{p['id']}")])
                buttons.append([InlineKeyboardButton("❌ Skip / No Playlist", callback_data="pl_none")])
                
                await callback_query.message.edit_text(
                    "Select a playlist (optional):", 
                    reply_markup=InlineKeyboardMarkup(buttons)
                )
        except Exception as e:
            await callback_query.message.edit_text(f"❌ Error accessing YouTube: {e}\n\nPlease try /login again.")
            user_states[user_id] = {}

    @bot.on_callback_query(filters.regex("^pl_"))
    async def playlist_callback(client, callback_query):
        user_id = callback_query.from_user.id
        pl_id = callback_query.data.split("_")[1]
        if pl_id == "none": pl_id = None
        
        state_data = user_states.get(user_id)
        if not state_data or "video_message_id" not in state_data: 
            return await callback_query.answer("Error: Video context lost.", show_alert=True)
        
        try:
            video_msg_id = state_data["video_message_id"]
            original_chat_id = state_data["chat_id"]
            print(f"DEBUG: Adding task (with playlist) for user {user_id} with video_id {video_msg_id} from chat {original_chat_id}")
            await queue_manager.add_task(
                user_id, 
                original_chat_id, 
                video_msg_id, 
                {
                    "title": state_data["title"], 
                    "description": state_data["description"],
                    "privacy": state_data["privacy"],
                    "playlist_id": pl_id
                }
            )
            await callback_query.message.edit_text("✅ Video added to queue!")
            user_states[user_id] = {}
        except Exception as e:
            await callback_query.message.edit_text(f"❌ Error adding to queue: {e}")
            user_states[user_id] = {}
