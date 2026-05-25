import os
import google.oauth2.credentials
import google_auth_oauthlib.flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import config
from database.db_manager import db

SCOPES = ['https://www.googleapis.com/auth/youtube.upload', 'https://www.googleapis.com/auth/youtube.readonly']

class YouTubeService:
    def __init__(self):
        self.client_config = {
            "web": {
                "client_id": config.GOOGLE_CLIENT_ID,
                "client_secret": config.GOOGLE_CLIENT_SECRET,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": ["http://localhost"] # Placeholder for copy-paste flow
            }
        }

    def get_auth_url(self):
        flow = google_auth_oauthlib.flow.InstalledAppFlow.from_client_config(
            self.client_config, scopes=SCOPES)
        flow.redirect_uri = "https://localhost" # dummy
        auth_url, _ = flow.authorization_url(prompt='consent')
        return auth_url

    def get_credentials_from_code(self, code):
        flow = google_auth_oauthlib.flow.InstalledAppFlow.from_client_config(
            self.client_config, scopes=SCOPES)
        flow.redirect_uri = "https://localhost" # must match what was used for url
        flow.fetch_token(code=code)
        return flow.credentials.to_json()

    def get_service(self, creds_json):
        creds = google.oauth2.credentials.Credentials.from_authorized_user_info(
            json.loads(creds_json), SCOPES)
        return build('youtube', 'v3', credentials=creds)

    def get_playlists(self, user_id):
        user = db.get_user(user_id)
        if not user["google_creds"]:
            return []
        
        import json
        creds = google.oauth2.credentials.Credentials.from_authorized_user_info(
            json.loads(user["google_creds"]), SCOPES)
        
        youtube = build('youtube', 'v3', credentials=creds)
        
        request = youtube.playlists().list(
            part="snippet,contentDetails",
            mine=True,
            maxResults=50
        )
        response = request.execute()
        
        playlists = []
        for item in response.get('items', []):
            playlists.append({
                "id": item['id'],
                "title": item['snippet']['title']
            })
        return playlists

    async def upload_video(self, user_id, file_path, title, description, privacy="private", playlist_id=None, progress_callback=None):
        user = db.get_user(user_id)
        if not user["google_creds"]:
            raise Exception("User not logged in to YouTube")
        
        import json
        creds = google.oauth2.credentials.Credentials.from_authorized_user_info(
            json.loads(user["google_creds"]), SCOPES)
        
        youtube = build('youtube', 'v3', credentials=creds)

        body = {
            'snippet': {
                'title': title,
                'description': description,
            },
            'status': {
                'privacyStatus': privacy,
                'selfDeclaredMadeForKids': False,
            }
        }

        media = MediaFileUpload(
            file_path,
            chunksize=1024*1024, # 1MB chunks
            resumable=True
        )

        request = youtube.videos().insert(
            part=','.join(body.keys()),
            body=body,
            media_body=media
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status and progress_callback:
                progress_callback(status.progress())
        
        # If playlist_id provided, add video to playlist
        if playlist_id and response.get("id"):
            youtube.playlistItems().insert(
                part="snippet",
                body={
                    "snippet": {
                        "playlistId": playlist_id,
                        "resourceId": {
                            "kind": "youtube#video",
                            "videoId": response.get("id")
                        }
                    }
                }
            ).execute()

        return response

yt_service = YouTubeService()
