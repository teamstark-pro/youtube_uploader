from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from database.db_manager import db
from services.youtube import yt_service
import config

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
        auth_url = yt_service.get_auth_url()
        await message.reply_text(
            "Click the link below to authorize your YouTube account, then send the code here:\n\n"
            f"[Authorize here]({auth_url})",
            disable_web_page_preview=True
        )
        user_states[message.from_user.id] = {"state": "AWAITING_AUTH_CODE"}

    @bot.on_message(filters.command("help"))
    async def help_handler(client, message):
        help_text = (
            "Available Commands:\n"
            "/start - Welcome message\n"
            "/login - Connect YouTube account\n"
            "/help - Show this message\n\n"
            "To upload: Just send a video file!"
        )
        await message.reply_text(help_text)

    # Admin commands
    @bot.on_message(filters.command("approve") & filters.user(config.ADMIN_ID))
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

    @bot.on_message(filters.command("ban") & filters.user(config.ADMIN_ID))
    async def ban_handler(client, message):
        try:
            target_id = message.text.split()[1]
            db.ban_user(target_id)
            await message.reply_text(f"🚫 Banned user {target_id}")
        except: pass

    @bot.on_message(filters.command("broadcast") & filters.user(config.ADMIN_ID))
    async def broadcast_handler(client, message):
        msg_text = message.text.split(None, 1)[1]
        count = 0
        for user_id in db.data["users"]:
            try:
                await bot.send_message(user_id, msg_text)
                count += 1
            except: pass
        await message.reply_text(f"✅ Broadcasted to {count} users.")

    @bot.on_message(filters.private)
    async def message_handler(client, message: Message):
        user_id = message.from_user.id
        user = db.get_user(user_id)

        if user.get("banned"):
            return await message.reply_text("🚫 You are banned from using this bot.")

        state_data = user_states.get(user_id, {})
        state = state_data.get("state")

        # Handling auth code
        if state == "AWAITING_AUTH_CODE":
            try:
                code = message.text
                creds_json = yt_service.get_credentials_from_code(code)
                db.update_user(user_id, google_creds=creds_json)
                await message.reply_text("✅ Successfully logged in! Now you can send videos.")
                user_states[user_id] = {}
            except Exception as e:
                await message.reply_text(f"❌ Authentication failed: {e}")
            return

        # Handling video metadata flow
        if state == "AWAITING_TITLE":
            state_data["title"] = message.text
            state_data["state"] = "AWAITING_DESCRIPTION"
            await message.reply_text("Great! Now send the description:")
            return

        if state == "AWAITING_DESCRIPTION":
            state_data["description"] = message.text
            state_data["state"] = "AWAITING_PRIVACY"
            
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
        if not state_data: return
        
        state_data["privacy"] = privacy
        
        # Now ask for playlist
        playlists = yt_service.get_playlists(user_id)
        if not playlists:
            # No playlists, just queue it
            await queue_manager.add_task(
                user_id, 
                state_data["chat_id"], 
                state_data["message_id"], 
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

    @bot.on_callback_query(filters.regex("^pl_"))
    async def playlist_callback(client, callback_query):
        user_id = callback_query.from_user.id
        pl_id = callback_query.data.split("_")[1]
        if pl_id == "none": pl_id = None
        
        state_data = user_states.get(user_id)
        if not state_data: return
        
        await queue_manager.add_task(
            user_id, 
            state_data["chat_id"], 
            state_data["message_id"], 
            {
                "title": state_data["title"], 
                "description": state_data["description"],
                "privacy": state_data["privacy"],
                "playlist_id": pl_id
            }
        )
        await callback_query.message.edit_text("✅ Video added to queue!")
        user_states[user_id] = {}

        # Handling new video
        if message.video or message.document:
            if not user.get("google_creds"):
                return await message.reply_text("❌ Please /login first.")
            
            if user["used_today"] >= user["limit"]:
                return await message.reply_text(f"❌ You have reached your daily limit of {user['limit']} uploads.")

            user_states[user_id] = {
                "state": "AWAITING_TITLE",
                "chat_id": message.chat.id,
                "message_id": message.id
            }
            await message.reply_text("I received your video! Please send the Title for YouTube:")
