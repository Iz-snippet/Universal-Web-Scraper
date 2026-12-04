"""Load optional API credentials without exposing their values."""
from dataclasses import dataclass
import os
from dotenv import load_dotenv
from dotenv import set_key

load_dotenv()

@dataclass(frozen=True)
class APIConfig:
    youtube_key: str
    reddit_client_id: str
    reddit_client_secret: str
    reddit_user_agent: str
    openai_key: str

    @property
    def youtube_configured(self): return bool(self.youtube_key)
    @property
    def reddit_configured(self): return bool(self.reddit_client_id and self.reddit_client_secret and self.reddit_user_agent)
    @property
    def ai_configured(self): return bool(self.openai_key)

def get_api_config():
    try:
        import streamlit as st
        secrets = st.secrets
    except Exception:
        secrets = {}
    def val(name): return str(os.getenv(name) or secrets.get(name, ""))
    return APIConfig(val("YOUTUBE_API_KEY"), val("REDDIT_CLIENT_ID"), val("REDDIT_CLIENT_SECRET"), val("REDDIT_USER_AGENT"), val("OPENAI_API_KEY"))

def save_api_config(values, path=".env"):
    """Persist only explicitly supplied credentials in the git-ignored local .env file."""
    allowed={"YOUTUBE_API_KEY","REDDIT_CLIENT_ID","REDDIT_CLIENT_SECRET","REDDIT_USER_AGENT","OPENAI_API_KEY"}
    for name,value in values.items():
        if name in allowed and value:
            set_key(path,name,value,quote_mode="always")
            os.environ[name]=value
