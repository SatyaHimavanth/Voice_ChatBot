import pyttsx3
import base64
import logging
import tempfile
import os
from typing import Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TTSService:
    """Text-to-Speech service using pyttsx3."""

    def __init__(self):
        self.engine = None
        self._initialize()

    def _initialize(self) -> None:
        """Initialize the TTS engine."""
        logger.info("Initializing TTS engine")
        try:
            self.engine = pyttsx3.init()

            # Configure voice properties
            voices = self.engine.getProperty('voices')
            # Try to find a good English voice
            for voice in voices:
                if 'english' in voice.name.lower():
                    self.engine.setProperty('voice', voice.id)
                    break

            # Set speech rate (words per minute)
            self.engine.setProperty('rate', 170)

            # Set volume (0.0 to 1.0)
            self.engine.setProperty('volume', 1.0)

            logger.info("TTS engine initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize TTS engine: {e}")
            raise

    def list_voices(self) -> list[dict[str, str]]:
        """Return available backend voices."""
        if not self.engine:
            return []

        voices = self.engine.getProperty('voices') or []
        return [
            {
                "id": voice.id,
                "name": voice.name,
                "languages": ",".join(
                    lang.decode("utf-8", errors="ignore") if isinstance(lang, bytes) else str(lang)
                    for lang in (voice.languages or [])
                ),
            }
            for voice in voices
        ]

    def get_current_voice(self) -> Optional[str]:
        """Return the currently selected backend voice id."""
        if not self.engine:
            return None
        return self.engine.getProperty('voice')

    def speak_with_settings(
        self,
        text: str,
        voice_id: Optional[str] = None,
        rate: Optional[int] = None,
    ) -> Optional[bytes]:
        """Temporarily apply voice/rate settings and synthesize text."""
        if not self.engine:
            return None

        original_voice = self.engine.getProperty('voice')
        original_rate = self.engine.getProperty('rate')

        try:
            if voice_id:
                self.engine.setProperty('voice', voice_id)
            if rate:
                self.engine.setProperty('rate', rate)
            return self.speak(text)
        finally:
            self.engine.setProperty('voice', original_voice)
            self.engine.setProperty('rate', original_rate)

    def speak(self, text: str) -> Optional[bytes]:
        """
        Convert text to speech and return audio bytes.

        Args:
            text: Text to convert to speech

        Returns:
            Audio data as bytes, or None if failed
        """
        if not text:
            return None

        logger.info(f"Converting text to speech: {text[:50]}...")

        try:
            # Create a temporary file for the audio output
            with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as temp_file:
                temp_path = temp_file.name

            # Save to file
            self.engine.save_to_file(text, temp_path)
            self.engine.runAndWait()

            # Read the audio file
            with open(temp_path, 'rb') as f:
                audio_data = f.read()

            # Clean up
            try:
                os.remove(temp_path)
            except:
                pass

            logger.info(f"Audio generated: {len(audio_data)} bytes")
            return audio_data

        except Exception as e:
            logger.error(f"TTS error: {e}")
            return None

    def speak_to_base64(self, text: str) -> Optional[str]:
        """
        Convert text to speech and return base64 encoded audio.

        Args:
            text: Text to convert to speech

        Returns:
            Base64 encoded audio string, or None if failed
        """
        audio_data = self.speak(text)
        if audio_data:
            return base64.b64encode(audio_data).decode('utf-8')
        return None

    def speak_to_base64_with_settings(
        self,
        text: str,
        voice_id: Optional[str] = None,
        rate: Optional[int] = None,
    ) -> Optional[str]:
        """Synthesize text to base64 audio with temporary voice settings."""
        audio_data = self.speak_with_settings(text, voice_id=voice_id, rate=rate)
        if audio_data:
            return base64.b64encode(audio_data).decode('utf-8')
        return None

    def set_rate(self, rate: int) -> None:
        """Set the speech rate (words per minute)."""
        if self.engine:
            self.engine.setProperty('rate', rate)

    def set_volume(self, volume: float) -> None:
        """Set the speech volume (0.0 to 1.0)."""
        if self.engine:
            self.engine.setProperty('volume', max(0.0, min(1.0, volume)))


# Singleton instance
_tts_service: Optional[TTSService] = None


def get_tts_service() -> TTSService:
    """Get the singleton TTS service instance."""
    global _tts_service
    if _tts_service is None:
        _tts_service = TTSService()
    return _tts_service
