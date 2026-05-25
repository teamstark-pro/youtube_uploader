import os
from dotenv import load_dotenv

load_dotenv()

API_ID = int(os.getenv("API_ID", 0))
API_HASH = os.getenv("API_HASH", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SESSION_STRING = os.getenv("SESSION_STRING", "")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", 0))

# Database settings
DB_PATH = "database.json"
BACKUP_INTERVAL = 1800  # 30 minutes

# Upload settings
DOWNLOAD_DIR = "uploads"
