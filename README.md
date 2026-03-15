## Project Overview

Full-stack realtime voice chatbot application with Python backend (FastAPI) and React frontend. The application converts voice input to text using OpenAI's Whisper model, processes it through an LLM (via LangChain + Azure OpenAI), and responds with synthesized speech using pyttsx3.

## Common Commands

### Backend
```bash
cd backend
uv sync              # Install dependencies from pyproject.toml
uv run uvicorn app.main:app --reload   # Start FastAPI server on port 8000
```

### Frontend
```bash
cd frontend
npm install         # Install dependencies (already run)
npm run dev         # Start development server (port 5173)
npm run build       # Build for production
npm run lint        # Run ESLint
npm run preview     # Preview production build
```

## Architecture

### Backend Structure (`backend/`)
```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI application entry point
│   ├── config.py         # Configuration settings
│   └── websocket_router.py  # WebSocket endpoints
├── services/
│   ├── stt_service.py    # Whisper speech-to-text
│   ├── llm_service.py    # LangChain + Azure OpenAI
│   ├── tts_service.py    # pyttsx3 text-to-speech
│   └── conversation_service.py  # Pipeline orchestration
├── models/
│   └── schemas.py        # Pydantic schemas
├── utils/
│   └── audio_buffer.py  # Audio buffering and silence detection
├── llms.py               # LLM initialization (uses init_chat_model)
├── .env                  # Environment variables
└── pyproject.toml        # Dependencies
```

### Frontend Structure (`frontend/src/`)
```
frontend/src/
├── components/
│   ├── VoiceRecorder.jsx  # Microphone capture and recording UI
│   └── ChatWindow.jsx     # Conversation display
├── services/
│   ├── audioCapture.js    # Web Audio API microphone capture
│   └── websocket.js       # WebSocket communication
├── App.jsx                # Main application
├── App.css                # Component styles
├── index.css              # Base styles
└── main.jsx               # Entry point
```

### WebSocket Protocol

**Client → Server:**
```json
{"type": "init", "session_id": "default"}
{"type": "audio_chunk", "data": "<base64 audio>"}
{"type": "stop"}
{"type": "clear_history"}
```

**Server → Client:**
```json
{"type": "ready", "status": "connected"}
{"type": "transcript", "text": "user speech"}
{"type": "response", "text": "assistant reply", "audio": "<base64 audio>"}
{"type": "error", "message": "error message"}
```

### Data Flow
1. User clicks microphone button to start recording
2. Frontend captures audio using Web Audio API (16kHz, mono, PCM 16-bit)
3. Audio chunks streamed via WebSocket to backend
4. Backend buffers audio and detects silence (end of speech)
5. Whisper transcribes buffered audio to text
6. Text sent to LangChain with conversation memory
7. Azure OpenAI generates response
8. pyttsx3 converts response to speech (WAV format)
9. Base64-encoded audio sent back to frontend
10. Frontend plays audio response

## Environment Variables

### Backend (.env)
```
CHAT_MODEL=azure_openai:gpt-4.1
CHAT_DEPLOYMENT_NAME=gpt-4.1
AZURE_OPENAI_API_VERSION=2024-12-01-preview
AZURE_OPENAI_ENDPOINT=<your-endpoint>
AZURE_OPENAI_API_KEY=<your-key>
WHISPER_MODEL_SIZE=base
```

### Frontend (.env)
```
VITE_WS_HOST=localhost:8000
```
