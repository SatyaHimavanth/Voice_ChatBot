/**
 * Audio capture service using Web Audio API
 * Captures microphone audio in small chunks for streaming
 */

class AudioCapture {
  constructor() {
    this.mediaRecorder = null;
    this.audioContext = null;
    this.stream = null;
    this.isRecording = false;
    this.onChunk = null;
    this.sampleRate = 16000;
  }

  /**
   * Start capturing audio from the microphone
   * @param {Function} onChunk - Callback function for each audio chunk
   * @returns {Promise<boolean>} - Success status
   */
  async start(onChunk) {
    if (this.isRecording) {
      console.warn('Already recording');
      return true;
    }

    this.onChunk = onChunk;

    try {
      // Request microphone access
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          sampleRate: this.sampleRate,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        }
      });

      // Create audio context for processing
      this.audioContext = new AudioContext({
        sampleRate: this.sampleRate
      });

      // Create source from stream
      const source = this.audioContext.createMediaStreamSource(this.stream);

      // Create a ScriptProcessorNode to process audio in chunks
      const bufferSize = 4096;
      this.processor = this.audioContext.createScriptProcessor(bufferSize, 1, 1);

      source.connect(this.processor);
      this.processor.connect(this.audioContext.destination);

      // Handle audio data
      this.processor.onaudioprocess = (event) => {
        const inputBuffer = event.inputBuffer;
        const channelData = inputBuffer.getChannelData(0);

        // Convert Float32Array to Int16Array (PCM 16-bit)
        const pcmData = this.floatTo16BitPCM(channelData);

        // Call the callback with audio chunk
        if (this.onChunk) {
          this.onChunk(pcmData);
        }
      };

      this.isRecording = true;
      console.log('Audio capture started');
      return true;

    } catch (error) {
      console.error('Failed to start audio capture:', error);
      this.cleanup();
      return false;
    }
  }

  /**
   * Stop capturing audio
   */
  stop() {
    if (!this.isRecording) {
      return;
    }

    this.cleanup();
    this.isRecording = false;
    console.log('Audio capture stopped');
  }

  /**
   * Clean up resources
   */
  cleanup() {
    if (this.processor) {
      this.processor.disconnect();
      this.processor = null;
    }

    if (this.audioContext) {
      this.audioContext.close();
      this.audioContext = null;
    }

    if (this.stream) {
      this.stream.getTracks().forEach(track => track.stop());
      this.stream = null;
    }

    this.onChunk = null;
  }

  /**
   * Convert Float32Array to Int16Array (PCM 16-bit)
   * @param {Float32Array} float32Array - Input audio data
   * @returns {Int16Array} - PCM 16-bit audio data
   */
  floatTo16BitPCM(float32Array) {
    const int16Array = new Int16Array(float32Array.length);
    for (let i = 0; i < float32Array.length; i++) {
      // Clamp values between -1 and 1
      const sample = Math.max(-1, Math.min(1, float32Array[i]));
      // Convert to Int16
      int16Array[i] = sample < 0 ? sample * 0x8000 : sample * 0x7FFF;
    }
    return int16Array;
  }

  /**
   * Check if recording is active
   * @returns {boolean}
   */
  getIsRecording() {
    return this.isRecording;
  }
}

// Export singleton instance
const audioCapture = new AudioCapture();
export default audioCapture;