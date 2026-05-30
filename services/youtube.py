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
                "redirect_uris": ["https://localhost"] # Placeholder for copy-paste flow
            }
        }
        self.flows = {}

    def get_auth_url(self, user_id):
        flow = google_auth_oauthlib.flow.Flow.from_client_config(
            self.client_config, 
            scopes=SCOPES,
            redirect_uri=self.client_config["web"]["redirect_uris"][0]
        )
        auth_url, _ = flow.authorization_url(prompt='consent', access_type='offline')
        self.flows[user_id] = flow
        return auth_url

    def get_credentials_from_code(self, user_id, code):
        flow = self.flows.get(user_id)
        if not flow:
            # Fallback if flow was lost (e.g. bot restart)
            flow = google_auth_oauthlib.flow.Flow.from_client_config(
                self.client_config, 
                scopes=SCOPES,
                redirect_uri=self.client_config["web"]["redirect_uris"][0]
            )
        
        flow.fetch_token(code=code)
        if user_id in self.flows:
            del self.flows[user_id]
        return flow.credentials.to_json()

    def get_service(self, creds_json):
        import json
        from google.auth.transport.requests import Request
        creds_data = json.loads(creds_json)
        creds = google.oauth2.credentials.Credentials.from_authorized_user_info(
            creds_data, SCOPES)
        
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as e:
                logger.error(f"Failed to refresh token: {e}")
                raise Exception("YouTube session expired. Please /login again.")
                
        return build('youtube', 'v3', credentials=creds, static_discovery=False)

    def get_playlists(self, user_id):
        user = db.get_user(user_id)
        if not user["google_creds"]:
            return []
        
        try:
            youtube = self.get_service(user["google_creds"])
            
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
        except Exception as e:
            logger.error(f"Error fetching playlists: {e}")
            raise e

    async def upload_video(self, user_id, file_path, title, description, privacy="private", playlist_id=None, progress_callback=None):
        user = db.get_user(user_id)
        if not user["google_creds"]:
            raise Exception("User not logged in to YouTube")
        
        try:
            youtube = self.get_service(user["google_creds"])

            body = {
                'snippet': {
                    'title': title,
                    'description': description,
                    'categoryId': '22' # Default to People & Blogs
                },
                'status': {
                    'privacyStatus': privacy,
                    'selfDeclaredMadeForKids': False,
                }
            }

            # Use larger chunk size for better reliability/speed on large files
            # Ensure we detect the correct mimetype from the file extension
            import mimetypes
            mime_type, _ = mimetypes.guess_type(file_path)
            if not mime_type:
                mime_type = 'application/octet-stream'

            media = MediaFileUpload(
                file_path,
                mimetype=mime_type,
                chunksize=5*1024*1024, # 5MB chunks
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
        except Exception as e:
            logger.error(f"Upload error: {e}")
            raise e

yt_service = YouTubeService()
