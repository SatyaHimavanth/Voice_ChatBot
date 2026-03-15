import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Azure OpenAI Configuration
    # Using model name from CHAT_MODEL env var (e.g., "azure_openai:gpt-4.1")
    CHAT_MODEL = os.getenv("CHAT_MODEL", "azure_openai:gpt-4.1")
    CHAT_DEPLOYMENT_NAME = os.getenv("CHAT_DEPLOYMENT_NAME", "gpt-4.1")

    AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
    AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
    AZURE_OPENAI_DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4.1")
    AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")

    # Whisper Configuration
    WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "base")
    WHISPER_MODEL_DIR = os.getenv("WHISPER_MODEL_DIR", "./models")

    # Audio Configuration
    SAMPLE_RATE = 16000
    CHANNELS = 1
    CHUNK_SIZE = 1024

    # WebSocket Configuration
    WS_BUFFER_SIZE = 4096
    SILENCE_THRESHOLD = 0.01
    SILENCE_DURATION = 1.5  # seconds to wait for speech to end
    TRANSCRIPT_PREVIEW_MIN_DURATION = float(os.getenv("TRANSCRIPT_PREVIEW_MIN_DURATION", "1.0"))
    TRANSCRIPT_PREVIEW_INTERVAL = float(os.getenv("TRANSCRIPT_PREVIEW_INTERVAL", "1.0"))
