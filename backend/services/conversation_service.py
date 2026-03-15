import logging
from typing import Optional, Dict, Any
from services.stt_service import get_stt_service
from services.llm_service import get_llm_service
from utils.audio_buffer import AudioBuffer, SilenceDetector
from app.config import Config

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ConversationService:
    """Service that orchestrates the conversation pipeline: STT -> LLM."""

    def __init__(self, session_id: str = "default"):
        self.session_id = session_id
        self.audio_buffer = AudioBuffer(max_duration=30.0)
        self.silence_detector = SilenceDetector(
            threshold=Config.SILENCE_THRESHOLD,
            min_silence_duration=Config.SILENCE_DURATION
        )
        self.stt_service = get_stt_service()
        self.llm_service = get_llm_service()
        self.is_processing = False
        self.pending_transcript = ""
        self.last_preview_transcript = ""
        self.last_preview_duration = 0.0
        logger.info(f"ConversationService initialized for session: {session_id}")

    def process_audio_chunk(self, chunk: bytes) -> Dict[str, Any]:
        """
        Process an incoming audio chunk.

        Args:
            chunk: Raw audio bytes

        Returns:
            Dict with status and optional transcript/response
        """
        # Add chunk to buffer
        self.audio_buffer.add_chunk(chunk)

        speech_ended = self.silence_detector.process_chunk(chunk)

        if speech_ended and not self.is_processing:
            return self._prepare_transcript_for_review()

        preview = self._maybe_build_transcript_preview()
        if preview:
            return preview

        return {"type": "listening", "status": "waiting"}

    def _maybe_build_transcript_preview(self) -> Optional[Dict[str, Any]]:
        """Build an interim transcript preview from the current audio buffer."""
        if self.is_processing or self.pending_transcript:
            return None

        duration = self.audio_buffer.get_duration()
        if duration < Config.TRANSCRIPT_PREVIEW_MIN_DURATION:
            return None

        if (duration - self.last_preview_duration) < Config.TRANSCRIPT_PREVIEW_INTERVAL:
            return None

        if not self.silence_detector.speech_active:
            return None

        try:
            preview_text = self.stt_service.transcribe(self.audio_buffer.get_audio_data() or b"")
        except Exception as e:
            logger.warning(f"Transcript preview failed: {e}")
            return None

        self.last_preview_duration = duration
        if not preview_text or preview_text == self.last_preview_transcript:
            return None

        self.last_preview_transcript = preview_text
        return {
            "type": "transcript_preview",
            "text": preview_text,
            "status": "streaming",
        }

    def _prepare_transcript_for_review(self) -> Dict[str, Any]:
        """Transcribe the current buffer and return a draft for user review."""
        self.is_processing = True
        logger.info("Preparing transcript draft for user review...")

        try:
            audio_data = self.audio_buffer.get_audio_data()
            if not audio_data:
                self._reset()
                return {"type": "error", "message": "No audio data"}

            transcript = self.stt_service.transcribe(audio_data)
            logger.info(f"Transcript: {transcript}")

            if not transcript:
                self._reset()
                return {"type": "transcript_ready", "text": "", "status": "no_speech_detected"}

            self.pending_transcript = transcript
            self.audio_buffer.clear()
            self.silence_detector.reset()
            self.is_processing = False
            self.last_preview_transcript = transcript
            self.last_preview_duration = 0.0

            return {
                "type": "transcript_ready",
                "text": transcript,
                "status": "review_required",
            }

        except Exception as e:
            logger.error(f"Error preparing transcript draft: {e}")
            self._reset()
            return {"type": "error", "message": str(e)}

    def submit_transcript(self, transcript: str) -> Dict[str, Any]:
        """Submit a reviewed transcript to the LLM pipeline."""
        cleaned_transcript = transcript.strip()
        if not cleaned_transcript:
            self.pending_transcript = ""
            return {"type": "error", "message": "Transcript is empty"}

        self.is_processing = True
        logger.info(f"Submitting reviewed transcript: {cleaned_transcript}")

        try:
            response_text = self.llm_service.chat(cleaned_transcript, thread_id=self.session_id)
            logger.info(f"LLM Response: {response_text}")

            result = {
                "type": "response",
                "transcript": cleaned_transcript,
                "text": response_text,
                "status": "success",
            }

            self.pending_transcript = ""
            self._reset()
            return result

        except Exception as e:
            logger.error(f"Error submitting reviewed transcript: {e}")
            self.is_processing = False
            return {"type": "error", "message": str(e)}

    def _reset(self) -> None:
        """Reset the service state for next conversation turn."""
        self.is_processing = False
        self.audio_buffer.clear()
        self.silence_detector.reset()
        self.last_preview_duration = 0.0
        self.last_preview_transcript = ""
        logger.info("Conversation service reset")

    def clear_history(self) -> None:
        """Clear conversation history."""
        self.llm_service.clear_history(thread_id=self.session_id)
        self.pending_transcript = ""
        self._reset()
        logger.info("Conversation history cleared")

    def force_process(self) -> Dict[str, Any]:
        """
        Force transcript finalization of current buffer regardless of silence detection.
        """
        if self.audio_buffer.is_empty():
            return {"type": "error", "message": "No audio to process"}

        self.silence_detector.speech_active = True
        self.silence_detector.silence_counter = self.silence_detector.min_silence_duration
        return self._prepare_transcript_for_review()


# Store active conversation sessions
_conversations: Dict[str, ConversationService] = {}


def get_conversation_service(session_id: str = "default") -> ConversationService:
    """Get or create a conversation service for the given session."""
    if session_id not in _conversations:
        _conversations[session_id] = ConversationService(session_id)
    return _conversations[session_id]


def remove_conversation_service(session_id: str) -> None:
    """Remove a conversation service."""
    if session_id in _conversations:
        del _conversations[session_id]
