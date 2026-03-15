import { useCallback, useEffect, useRef, useState } from 'react';
import audioCapture from '../services/audioCapture';
import wsService from '../services/websocket';

function VoiceRecorder({
  onTranscriptPreview,
  onTranscriptReady,
  onResponse,
  onStatusChange,
  onError,
  ttsMode = 'browser',
  selectedVoiceId = '',
  speechSpeed = 1,
  disabled = false,
}) {
  const [isRecording, setIsRecording] = useState(false);
  const [isConnected, setIsConnected] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const statusRef = useRef('idle');

  useEffect(() => {
    const handleReady = () => {
      setIsConnected(true);
      statusRef.current = 'ready';
      onStatusChange?.('ready');
    };

    const handleTranscriptPreviewEvent = (data) => {
      onTranscriptPreview?.(data.text);
    };

    const handleTranscriptReadyEvent = (data) => {
      setIsProcessing(false);
      const nextStatus = data.text ? 'review' : 'idle';
      statusRef.current = nextStatus;
      onStatusChange?.(nextStatus);
      onTranscriptReady?.(data.text);
    };

    const handleResponseEvent = (data) => {
      setIsProcessing(false);
      statusRef.current = 'idle';
      onStatusChange?.('idle');

      speakText(data.text);

      onResponse?.(data.text);
    };

    const handleErrorEvent = (data) => {
      setIsProcessing(false);
      setIsRecording(false);
      statusRef.current = 'error';
      onStatusChange?.('error');
      onError?.(data.message);
    };

    const handleListening = () => {
      statusRef.current = 'listening';
      onStatusChange?.('listening');
    };

    const handleDisconnected = () => {
      setIsConnected(false);
      setIsRecording(false);
      statusRef.current = 'disconnected';
      onStatusChange?.('disconnected');
    };

    wsService.on('ready', handleReady);
    wsService.on('transcript_preview', handleTranscriptPreviewEvent);
    wsService.on('transcript_ready', handleTranscriptReadyEvent);
    wsService.on('response', handleResponseEvent);
    wsService.on('error', handleErrorEvent);
    wsService.on('listening', handleListening);
    wsService.on('disconnected', handleDisconnected);

    return () => {
      wsService.off('ready', handleReady);
      wsService.off('transcript_preview', handleTranscriptPreviewEvent);
      wsService.off('transcript_ready', handleTranscriptReadyEvent);
      wsService.off('response', handleResponseEvent);
      wsService.off('error', handleErrorEvent);
      wsService.off('listening', handleListening);
      wsService.off('disconnected', handleDisconnected);
    };
  }, [onTranscriptPreview, onTranscriptReady, onResponse, onStatusChange, onError]);

  const handleAudioChunk = useCallback((chunk) => {
    if (wsService.isConnected()) {
      wsService.sendAudioChunk(chunk);
    }
  }, []);

  const startRecording = async () => {
    try {
      if (!wsService.isConnected()) {
        await wsService.connect();
        setIsConnected(true);
      }

      const success = await audioCapture.start(handleAudioChunk);
      if (!success) {
        throw new Error('Failed to start audio capture');
      }

      setIsRecording(true);
      statusRef.current = 'recording';
      onStatusChange?.('recording');
    } catch (error) {
      onError?.(error.message);
    }
  };

  const stopRecording = () => {
    audioCapture.stop();
    setIsRecording(false);

    if (wsService.isConnected()) {
      wsService.sendStop();
    }

    setIsProcessing(true);
    statusRef.current = 'processing';
    onStatusChange?.('processing');
  };

  const toggleRecording = () => {
    if (isRecording) {
      stopRecording();
      return;
    }

    if (!disabled) {
      startRecording();
    }
  };

  const getApiBaseUrl = () => {
    if (import.meta.env.VITE_API_BASE_URL) {
      return import.meta.env.VITE_API_BASE_URL;
    }

    const protocol = window.location.protocol;
    const host = import.meta.env.VITE_API_HOST || `${window.location.hostname}:8000`;
    return `${protocol}//${host}`;
  };

  const speakWithBackend = async (text) => {
    const response = await fetch(`${getApiBaseUrl()}/tts/speak`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        text,
        voice_id: selectedVoiceId || null,
        speed: speechSpeed,
      }),
    });

    if (!response.ok) {
      throw new Error('Backend speech synthesis failed');
    }

    const data = await response.json();
    if (!data.audio) {
      return;
    }

    const audioBytes = atob(data.audio);
    const audioArray = new Uint8Array(audioBytes.length);
    for (let i = 0; i < audioBytes.length; i++) {
      audioArray[i] = audioBytes.charCodeAt(i);
    }

    const blob = new Blob([audioArray], { type: 'audio/wav' });
    const url = URL.createObjectURL(blob);
    const audio = new Audio(url);
    audio.onended = () => URL.revokeObjectURL(url);
    await audio.play();
  };

  const speakWithBrowser = (text) => {
    if (!text || typeof window === 'undefined' || !window.speechSynthesis) {
      return;
    }

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = speechSpeed;
    utterance.pitch = 1;
    utterance.volume = 1;

    const voices = window.speechSynthesis.getVoices();
    if (selectedVoiceId) {
      const selectedVoice = voices.find((voice) => voice.voiceURI === selectedVoiceId);
      if (selectedVoice) {
        utterance.voice = selectedVoice;
      }
    }

    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  };

  const speakText = async (text) => {
    if (!text) {
      return;
    }

    try {
      if (ttsMode === 'backend') {
        window.speechSynthesis?.cancel();
        await speakWithBackend(text);
        return;
      }

      speakWithBrowser(text);
    } catch (error) {
      console.error('Failed to play speech:', error);
    }
  };

  useEffect(() => {
    return () => {
      if (isRecording) {
        audioCapture.stop();
      }
      if (typeof window !== 'undefined' && window.speechSynthesis) {
        window.speechSynthesis.cancel();
      }
    };
  }, [isRecording]);

  const icon = isProcessing ? '...' : isRecording ? 'Stop' : 'Mic';
  const statusLabel = !isConnected
    ? 'Disconnected'
    : isRecording
      ? 'Recording'
      : isProcessing
        ? 'Processing'
        : disabled
          ? 'Review'
          : 'Ready';

  return (
    <button
      className={`composer-mic ${isRecording ? 'recording' : ''} ${isProcessing ? 'processing' : ''}`}
      onClick={toggleRecording}
      disabled={disabled}
      type="button"
      aria-label={isRecording ? 'Stop recording' : 'Start recording'}
      title={statusLabel}
    >
      <span className="composer-mic-icon">{icon}</span>
    </button>
  );
}

export default VoiceRecorder;
