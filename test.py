import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / "backend" / ".env")
load_dotenv(PROJECT_DIR / ".env")

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

#gemini api key response test
async def main() -> None:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit(
            "GEMINI_API_KEY is not set. Add it to backend/.env or the project root .env."
        )

    client = genai.Client(api_key=api_key)

    response = await client.aio.models.generate_content(
        model=GEMINI_MODEL,
        contents="Reply with exactly: Gemini API connection successful.",
    )
    output = (response.text or "").strip()
    if not output:
        raise RuntimeError("Gemini returned an empty response.")

    print(f"Model: {GEMINI_MODEL}")
    print(f"Response: {output}")


if __name__ == "__main__":
    asyncio.run(main())