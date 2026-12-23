"""Optional text synthesis only."""
from functools import lru_cache
from google import genai
from app.config import GEMINI_API_KEY


@lru_cache(maxsize=1)
def _get_client():
    return genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
