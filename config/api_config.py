"""Load API credentials from Streamlit secrets, then the environment."""
from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class APIConfig:
    youtube_key: str
    gemini_key: str

    @property
    def youtube_configured(self): return bool(self.youtube_key)

    @property
    def gemini_configured(self): return bool(self.gemini_key)

def get_api_config():
    try:
        import streamlit as st
        secrets = st.secrets
    except ImportError:
        secrets = {}

    def value(name):
        try:
            secret = secrets.get(name, "")
        except FileNotFoundError:
            secret = ""
        return str(secret or os.getenv(name, "")).strip()

    return APIConfig(
        youtube_key=value("YOUTUBE_API_KEY"),
        gemini_key=value("GEMINI_API_KEY"),
    )
