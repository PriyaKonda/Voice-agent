from livekit.api import AccessToken, VideoGrants
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("LIVEKIT_API_KEY")
api_secret = os.getenv("LIVEKIT_API_SECRET")

token = (
    AccessToken(api_key, api_secret)
    .with_identity("test-user")
    .with_name("Test User")
    .with_grants(VideoGrants(
        room_join=True,
        room="resona-room"
    ))
)

print(token.to_jwt())