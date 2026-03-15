from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Dict
import logging
import json
from services.conversation_service import get_conversation_service, remove_conversation_service
from app.config import Config

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter()


class ConnectionManager:
    """Manages WebSocket connections."""

    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, session_id: str, websocket: WebSocket) -> None:
        """Accept a new WebSocket connection."""
        await websocket.accept()
        self.active_connections[session_id] = websocket
        logger.info(f"Client connected: {session_id}")

    def disconnect(self, session_id: str) -> None:
        """Remove a WebSocket connection."""
        if session_id in self.active_connections:
            del self.active_connections[session_id]
            logger.info(f"Client disconnected: {session_id}")

    async def send_message(self, session_id: str, message: dict) -> None:
        """Send a JSON message to a client."""
        if session_id in self.active_connections:
            try:
                await self.active_connections[session_id].send_json(message)
            except Exception as e:
                logger.error(f"Error sending message to {session_id}: {e}")


# Singleton connection manager
manager = ConnectionManager()


@router.websocket("/ws/voice")
async def voice_websocket(websocket: WebSocket):
    """
    WebSocket endpoint for real-time voice communication.

    Protocol:
    Client -> Server:
    - {"type": "audio_chunk", "data": <base64 encoded audio>}

    Server -> Client:
    - {"type": "transcript", "text": "user speech"}
    - {"type": "response", "text": "assistant reply"}
    - {"type": "error", "message": "error message"}
    """
    session_id = None

    try:
        # Accept the WebSocket connection first!
        await websocket.accept()
        logger.info("WebSocket accepted")

        # Wait for session init message
        init_message = await websocket.receive_json()
        if init_message.get("type") == "init":
            session_id = init_message.get("session_id", "default")
            manager.active_connections[session_id] = websocket
            logger.info(f"Session initialized: {session_id}")

            # Send ready message
            await websocket.send_json({
                "type": "ready",
                "status": "connected"
            })
        else:
            await websocket.close(code=4000, reason="Invalid init message")
            return

        # Main message loop
        while True:
            # Receive audio data
            data = await websocket.receive_bytes()

            # Process audio through conversation service
            conversation = get_conversation_service(session_id)
            result = conversation.process_audio_chunk(data)

            if result.get("type") == "transcript_preview":
                await websocket.send_json({
                    "type": "transcript_preview",
                    "text": result.get("text", "")
                })

            elif result.get("type") == "transcript_ready":
                await websocket.send_json({
                    "type": "transcript_ready",
                    "text": result.get("text", "")
                })

            elif result.get("type") == "response":
                await websocket.send_json({
                    "type": "transcript",
                    "text": result.get("transcript", "")
                })
                await websocket.send_json({
                    "type": "response",
                    "text": result.get("text", "")
                })

            elif result.get("type") == "listening":
                await websocket.send_json({
                    "type": "listening",
                    "status": result.get("status", "waiting")
                })

            elif result.get("type") == "error":
                await websocket.send_json({
                    "type": "error",
                    "message": result.get("message", "Unknown error")
                })

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        if session_id and session_id in manager.active_connections:
            try:
                await websocket.send_json({
                    "type": "error",
                    "message": str(e)
                })
            except:
                pass
    finally:
        if session_id:
            manager.disconnect(session_id)
            remove_conversation_service(session_id)


@router.websocket("/ws/voice/base64")
async def voice_websocket_base64(websocket: WebSocket):
    """
    WebSocket endpoint for base64 encoded audio communication.

    Protocol:
    Client -> Server:
    - {"type": "audio_chunk", "data": "<base64 audio data>"}

    Server -> Client:
    - {"type": "transcript", "text": "user speech"}
    - {"type": "response", "text": "assistant reply"}
    - {"type": "error", "message": "error message"}
    """
    session_id = None

    try:
        # Accept the WebSocket connection first!
        await websocket.accept()
        logger.info("WebSocket (base64) accepted")

        # Wait for session init message
        init_message = await websocket.receive_json()
        if init_message.get("type") == "init":
            session_id = init_message.get("session_id", "default")
            manager.active_connections[session_id] = websocket
            logger.info(f"Session initialized: {session_id}")

            await websocket.send_json({
                "type": "ready",
                "status": "connected"
            })
        else:
            await websocket.close(code=4000, reason="Invalid init message")
            return

        # Main message loop
        while True:
            message = await websocket.receive_json()

            if message.get("type") == "audio_chunk":
                import base64
                audio_data = base64.b64decode(message.get("data", ""))

                conversation = get_conversation_service(session_id)
                result = conversation.process_audio_chunk(audio_data)

                if result.get("type") == "transcript_preview":
                    await websocket.send_json({
                        "type": "transcript_preview",
                        "text": result.get("text", "")
                    })

                elif result.get("type") == "transcript_ready":
                    await websocket.send_json({
                        "type": "transcript_ready",
                        "text": result.get("text", "")
                    })

                elif result.get("type") == "response":
                    await websocket.send_json({
                        "type": "transcript",
                        "text": result.get("transcript", "")
                    })
                    await websocket.send_json({
                        "type": "response",
                        "text": result.get("text", "")
                    })

                elif result.get("type") == "error":
                    await websocket.send_json({
                        "type": "error",
                        "message": result.get("message", "Unknown error")
                    })

                elif result.get("type") == "listening":
                    await websocket.send_json({
                        "type": "listening",
                        "status": result.get("status", "waiting")
                    })

            elif message.get("type") == "stop":
                conversation = get_conversation_service(session_id)
                result = conversation.force_process()

                if result.get("type") == "transcript_ready":
                    await websocket.send_json({
                        "type": "transcript_ready",
                        "text": result.get("text", "")
                    })

                elif result.get("type") == "error":
                    await websocket.send_json({
                        "type": "error",
                        "message": result.get("message", "Unknown error")
                    })

            elif message.get("type") == "submit_transcript":
                conversation = get_conversation_service(session_id)
                result = conversation.submit_transcript(message.get("text", ""))

                if result.get("type") == "response":
                    await websocket.send_json({
                        "type": "transcript",
                        "text": result.get("transcript", "")
                    })
                    await websocket.send_json({
                        "type": "response",
                        "text": result.get("text", "")
                    })
                elif result.get("type") == "error":
                    await websocket.send_json({
                        "type": "error",
                        "message": result.get("message", "Unknown error")
                    })

            elif message.get("type") == "clear_history":
                conversation = get_conversation_service(session_id)
                conversation.clear_history()
                await websocket.send_json({
                    "type": "history_cleared"
                })

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        if session_id and session_id in manager.active_connections:
            try:
                await websocket.send_json({
                    "type": "error",
                    "message": str(e)
                })
            except:
                pass
    finally:
        if session_id:
            manager.disconnect(session_id)
            remove_conversation_service(session_id)
