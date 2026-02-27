#!/usr/bin/env python3
"""
Voice AI Assistant - Entry Point
Real-time voice conversation: Deepgram STT → GPT LLM → ElevenLabs TTS
"""

import asyncio
import logging
import sys
import os
from pathlib import Path

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv

# Load environment variables FIRST
load_dotenv()

from src.assistant import VoiceAssistant


def setup_logging():
    """Configure clean logging"""
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    # File handler - detailed logs
    file_handler = logging.FileHandler("logs/assistant.log")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(name)-20s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))

    # Console handler - warnings and errors only (keep terminal clean)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(logging.Formatter(
        "%(levelname)s: %(message)s"
    ))

    logging.basicConfig(
        level=logging.DEBUG,
        handlers=[file_handler, console_handler]
    )

    # Suppress noisy third-party loggers
    for noisy in ["httpx", "httpcore", "websockets", "urllib3", "asyncio"]:
        logging.getLogger(noisy).setLevel(logging.WARNING)


def validate_env():
    """Validate required environment variables before starting"""
    required = {
        "DEEPGRAM_API_KEY": "Deepgram STT API key",
        "ELEVEN_LABS_API_KEY": "ElevenLabs TTS API key",
        "OPENAI_API_KEY": "OpenAI GPT API key",
    }

    missing = []
    for var, description in required.items():
        if not os.getenv(var):
            missing.append(f"  • {var} ({description})")

    if missing:
        print("\n❌ Missing required environment variables in .env file:\n")
        for m in missing:
            print(m)
        print("\n👉 Copy .env.example to .env and fill in your API keys\n")
        sys.exit(1)

    print("✅ All API keys loaded successfully")


async def main():
    """Main async entry point"""
    setup_logging()
    validate_env()

    assistant = VoiceAssistant()
    await assistant.start()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nInterrupted by user. Goodbye! 👋\n")
        sys.exit(0)
