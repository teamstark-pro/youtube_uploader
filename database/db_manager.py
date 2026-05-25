import json
import os
import asyncio
from datetime import datetime
import config

class Database:
    def __init__(self, path=config.DB_PATH):
        self.path = path
        self.data = {
            "users": {},
            "admins": [config.ADMIN_ID],
            "settings": {
                "backup_interval": config.BACKUP_INTERVAL
            }
        }
        self.load()

    def load(self):
        if os.path.exists(self.path):
            with open(self.path, "r") as f:
                try:
                    self.data = json.load(f)
                except json.JSONDecodeError:
                    pass
        self.save()

    def save(self):
        with open(self.path, "w") as f:
            json.dump(self.data, f, indent=4)

    def get_user(self, user_id):
        user_id = str(user_id)
        if user_id not in self.data["users"]:
            self.data["users"][user_id] = {
                "google_creds": None,
                "limit": 1,
                "used_today": 0,
                "last_reset": str(datetime.now().date()),
                "banned": False,
                "premium": False,
                "playlists": []
            }
            self.save()
        
        # Reset daily limit if needed
        user = self.data["users"][user_id]
        today = str(datetime.now().date())
        if user["last_reset"] != today:
            user["used_today"] = 0
            user["last_reset"] = today
            self.save()
            
        return user

    def update_user(self, user_id, **kwargs):
        user_id = str(user_id)
        if user_id in self.data["users"]:
            self.data["users"][user_id].update(kwargs)
            self.save()

    def is_admin(self, user_id):
        return user_id in self.data["admins"]

    def ban_user(self, user_id):
        self.update_user(user_id, banned=True)

    def unban_user(self, user_id):
        self.update_user(user_id, banned=False)

    def set_limit(self, user_id, limit):
        self.update_user(user_id, limit=limit)

db = Database()
