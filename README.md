# Telegram-to-YouTube Uploader Bot

A powerful Telegram bot to upload videos up to 2GB to YouTube using Pyrogram (User account bridge) and YouTube Data API v3.

## Features
- Upload videos up to 2GB (bypassing Bot API 50MB limit).
- Google OAuth2 integration for user-specific uploads.
- Daily upload limits (configurable by admin).
- Admin controls (Ban/Unban, Set Limit, Broadcast).
- Automatic database backup every 30 minutes.
- JSON-based simple database.

## Setup

1. **Telegram API:**
   - Get `API_ID` and `API_HASH` from [my.telegram.org](https://my.telegram.org).
   - Get `BOT_TOKEN` from [@BotFather](https://t.me/BotFather).
   - Generate a `SESSION_STRING` for your user account (you can use tools like `@StringSessionGenBot` or a simple script).

2. **Google Cloud API:**
   - Create a project on [Google Cloud Console](https://console.cloud.google.com/).
   - Enable **YouTube Data API v3**.
   - Create **OAuth 2.0 Client IDs** (Desktop/Web).
   - Get `CLIENT_ID` and `CLIENT_SECRET`.

3. **Environment Variables:**
   - Rename `.env.example` to `.env`.
   - Fill in all the required values.

4. **Installation:**
   ```bash
   pip install -r requirements.txt
   ```

5. **Run:**
   ```bash
   python main.py
   ```

## Admin Commands
- `/approve <limit> <user_id>`: Set a user's daily upload limit.
- `/ban <user_id>`: Ban a user.
- `/unban <user_id>`: Unban a user.
- `/broadcast <message>`: Send a message to all bot users.
- `/backup`: Database is backed up automatically, but you can see it in your chat.

## Notes
- The bot uses a "bridge" user account to download large files. Make sure the user account is a member of the same chats or has access to the messages.
- Files are downloaded to the `uploads/` directory and deleted after upload.
