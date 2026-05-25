# Telegram-to-YouTube Uploader Bot Design

## 1. Overview
A Telegram bot that allows users to upload videos (up to 2GB) to their YouTube channels. It uses Pyrogram's MTProto support to bypass the 50MB Bot API limit and YouTube Data API v3 for uploads.

## 2. Tech Stack
- **Telegram Framework:** Pyrogram (Dual client: Bot + User Account)
- **YouTube API:** `google-api-python-client`, `google-auth-oauthlib`
- **Database:** JSON-based (Local file `database.json`)
- **Queue:** Internal `asyncio.Queue` with priority logic.

## 3. Architecture
- `main.py`: Entry point, initializes bot and user clients.
- `config.py`: Environment variable management.
- `database/`: JSON DB management.
- `handlers/`: Telegram command and message handlers.
- `services/`:
  - `youtube.py`: OAuth flow and upload logic.
  - `downloader.py`: Pyrogram user client for downloading files.
  - `queue_manager.py`: Handling concurrency and priority.
- `utils/`: Helpers for progress bars, formatting, etc.

## 4. Database Schema
```json
{
  "users": {
    "telegram_id": {
      "google_creds": "...", 
      "limit": 1,
      "used_today": 0,
      "last_reset": "YYYY-MM-DD",
      "banned": false,
      "premium": false
    }
  },
  "admins": [123456],
  "settings": {
    "backup_interval": 1800
  }
}
```

## 5. User Workflow
1. `/start` -> Welcome message.
2. `/login` -> Bot provides Google OAuth URL. User pastes code.
3. User sends a video.
4. Bot prompts for:
   - Title
   - Description
   - Privacy (Public/Private/Unlisted)
5. Task is enqueued.
6. User client downloads the file.
7. YouTube service uploads the file.
8. File is deleted; user is notified.

## 6. Admin Features
- `/approve <limit> <id>`
- `/ban <id>`
- `/unban <id>`
- `/broadcast <message>`
- Periodic DB backup sent to admin.
