import numpy as np
from collections import deque
from typing import Optional


class AudioBuffer:
    """Buffer for collecting audio chunks for processing."""

    def __init__(self, max_duration: float = 30.0):
        """
        Initialize audio buffer.

        Args:
            max_duration: Maximum duration in seconds to keep audio
        """
        self.max_duration = max_duration
        self.buffer = deque()
        self.sample_rate = 16000

    def add_chunk(self, chunk: bytes) -> None:
        """Add an audio chunk to the buffer."""
        self.buffer.append(chunk)

        # Calculate approximate duration and trim if needed
        total_samples = self.get_total_samples()
        max_samples = int(self.sample_rate * self.max_duration)
        while total_samples > max_samples and self.buffer:
            self.buffer.popleft()
            total_samples = self.get_total_samples()

    def get_audio_data(self) -> Optional[bytes]:
        """Get all audio data from buffer as bytes."""
        if not self.buffer:
            return None
        return b''.join(self.buffer)

    def get_total_samples(self) -> int:
        """Get approximate total number of samples in buffer."""
        if not self.buffer:
            return 0
        # Assuming 16-bit audio, 1 channel
        bytes_per_sample = 2
        return sum(len(chunk) // bytes_per_sample for chunk in self.buffer)

    def clear(self) -> None:
        """Clear the buffer."""
        self.buffer.clear()

    def is_empty(self) -> bool:
        """Check if buffer is empty."""
        return len(self.buffer) == 0

    def get_duration(self) -> float:
        """Get approximate duration of audio in seconds."""
        return self.get_total_samples() / self.sample_rate


class SilenceDetector:
    """Detect silence in audio stream to determine speech endpoints."""

    def __init__(self, threshold: float = 0.01, min_silence_duration: float = 1.0):
        """
        Initialize silence detector.

        Args:
            threshold: Amplitude threshold below which audio is considered silence
            min_silence_duration: Minimum duration of silence to trigger endpoint
        """
        self.threshold = threshold
        self.min_silence_duration = min_silence_duration
        self.silence_counter = 0
        self.speech_active = False
        self.sample_rate = 16000

    def process_chunk(self, chunk: bytes) -> bool:
        """
        Process an audio chunk and detect if speech has ended.

        Returns:
            True if silence threshold reached (speech ended)
        """
        # Convert bytes to numpy array
        audio_data = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32768.0

        # Calculate RMS amplitude
        rms = np.sqrt(np.mean(audio_data ** 2))

        if rms < self.threshold:
            # Silence detected
            self.silence_counter += len(chunk) / (self.sample_rate * 2)
            if self.speech_active and self.silence_counter >= self.min_silence_duration:
                # Speech has ended after a period of activity
                return True
        else:
            # Speech detected
            self.speech_active = True
            self.silence_counter = 0

        return False

    def reset(self) -> None:
        """Reset the silence detector state."""
        self.silence_counter = 0
        self.speech_active = False