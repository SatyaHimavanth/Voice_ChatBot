from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from contextlib import asynccontextmanager
import logging

from app.websocket_router import router as websocket_router
from services.stt_service import get_compute_runtime
from services.tts_service import get_tts_service

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TTSSpeakRequest(BaseModel):
    text: str
    voice_id: str | None = None
    speed: float = 1.0


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    logger.info("Starting Voice Chatbot Backend...")
    logger.info("WebSocket endpoint: /ws/voice or /ws/voice/base64")
    yield
    logger.info("Shutting down Voice Chatbot Backend...")


# Create FastAPI application
app = FastAPI(
    title="Voice Chatbot API",
    description="Real-time voice chatbot with STT, LLM, and TTS",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict this to frontend origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include WebSocket router
app.include_router(websocket_router)


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "running",
        "service": "voice-chatbot-backend",
        "version": "1.0.0",
        "stt_runtime": get_compute_runtime(),
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "stt_runtime": get_compute_runtime(),
    }


@app.get("/tts/voices")
async def tts_voices():
    """Return backend TTS voice metadata."""
    tts_service = get_tts_service()
    return {
        "voices": tts_service.list_voices(),
        "default_voice_id": tts_service.get_current_voice(),
    }


@app.post("/tts/speak")
async def tts_speak(payload: TTSSpeakRequest):
    """Synthesize text with backend TTS and return base64 audio."""
    text = payload.text.strip()
    if not text:
        return {"audio": None}

    rate = max(80, min(260, int(170 * payload.speed)))
    audio = get_tts_service().speak_to_base64_with_settings(
        text,
        voice_id=payload.voice_id,
        rate=rate,
    )
    return {"audio": audio}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
