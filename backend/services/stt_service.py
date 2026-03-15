import whisper
import numpy as np
import io
import wave
import logging
from typing import Optional
from app.config import Config

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_compute_device() -> tuple[str, bool, str]:
    """
    Detect available compute device and a safe Whisper precision mode.

    Returns:
        Tuple of (device_name, use_fp16, precision_label)
    """
    try:
        import torch

        if torch.cuda.is_available():
            device = "cuda"
            use_fp16 = True
            precision = "fp16"
            logger.info(f"CUDA detected: {torch.cuda.get_device_name(0)}")
            logger.info(f"CUDA memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.2f} GB")
            return device, use_fp16, precision

        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            device = "mps"
            use_fp16 = False
            precision = "fp32"
            logger.info("Apple Silicon MPS (Metal Performance Shaders) detected")
            logger.info("Using FP32 for Whisper because FP16 is not reliably supported outside CUDA")
            return device, use_fp16, precision

        device = "cpu"
        use_fp16 = False
        precision = "fp32"
        logger.info("No GPU detected, using CPU")
        return device, use_fp16, precision

    except ImportError:
        logger.warning("PyTorch not available, defaulting to CPU")
        return "cpu", False, "fp32"


def get_compute_runtime() -> dict[str, str | bool]:
    """Return the current compute backend and precision choice for Whisper."""
    device, use_fp16, precision = get_compute_device()
    return {
        "device": device,
        "use_fp16": use_fp16,
        "precision": precision,
    }


class STTService:
    """Speech-to-Text service using Whisper."""

    def __init__(self):
        self.model = None
        self.device = None
        self.use_fp16 = None
        self.precision = None
        self._load_model()

    def _load_model(self) -> None:
        """Load the Whisper model with optimal settings for the detected device."""
        self.device, self.use_fp16, self.precision = get_compute_device()

        logger.info(
            f"Loading Whisper model: {Config.WHISPER_MODEL_SIZE} on {self.device} with {self.precision}"
        )
        if self.use_fp16:
            logger.info("Using FP16 precision for better performance")
        else:
            logger.info("Using FP32 precision for compatibility")

        try:
            self.model = whisper.load_model(
                Config.WHISPER_MODEL_SIZE,
                download_root=Config.WHISPER_MODEL_DIR,
                device=self.device
            )
            model_device = getattr(getattr(self.model, "device", None), "type", self.device)
            self.device = model_device
            self.use_fp16 = model_device == "cuda"
            self.precision = "fp16" if self.use_fp16 else "fp32"
            logger.info(f"Whisper model loaded successfully on {self.device}")
            logger.info(f"Whisper inference precision set to {self.precision}")
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            raise

    def get_runtime_info(self) -> dict[str, str | bool]:
        """Return the actual runtime configuration used by the loaded model."""
        return {
            "device": self.device or "unknown",
            "use_fp16": bool(self.use_fp16),
            "precision": self.precision or "unknown",
            "model_size": Config.WHISPER_MODEL_SIZE,
        }

    def transcribe(self, audio_data: bytes) -> str:
        """
        Transcribe audio data to text.

        Args:
            audio_data: Raw audio bytes

        Returns:
            Transcribed text
        """
        if not audio_data:
            return ""

        try:
            # Convert bytes to numpy array
            audio_array = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0

            # Use Whisper to transcribe with appropriate settings
            result = self.model.transcribe(
                audio_array,
                language="en",
                fp16=self.use_fp16
            )
            text = result["text"].strip()

            logger.info(f"Transcription result: {text}")
            return text

        except Exception as e:
            logger.error(f"Transcription error: {e}")
            return ""

    def transcribe_wav(self, wav_data: bytes) -> str:
        """
        Transcribe WAV audio data to text.

        Args:
            wav_data: WAV format audio bytes

        Returns:
            Transcribed text
        """
        try:
            # Read WAV data
            with io.BytesIO(wav_data) as bio:
                with wave.open(bio, 'rb') as wav:
                    # Get audio parameters
                    frames = wav.readframes(wav.getnframes())
                    audio_array = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0

            # Transcribe
            result = self.model.transcribe(
                audio_array,
                language="en",
                fp16=self.use_fp16
            )
            text = result["text"].strip()

            logger.info(f"WAV Transcription result: {text}")
            return text

        except Exception as e:
            logger.error(f"WAV Transcription error: {e}")
            return ""


# Singleton instance
_stt_service: Optional[STTService] = None


def get_stt_service() -> STTService:
    """Get the singleton STT service instance."""
    global _stt_service
    if _stt_service is None:
        _stt_service = STTService()
    return _stt_service
