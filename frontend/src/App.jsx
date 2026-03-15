import { useCallback, useEffect, useRef, useState } from 'react';
import VoiceRecorder from './components/VoiceRecorder';
import ChatWindow from './components/ChatWindow';
import wsService from './services/websocket';
import './App.css';

function App() {
  const [messages, setMessages] = useState([]);
  const [status, setStatus] = useState('idle');
  const [error, setError] = useState(null);
  const [draftTranscript, setDraftTranscript] = useState('');
  const [isDraftReady, setIsDraftReady] = useState(false);
  const [isSubmittingDraft, setIsSubmittingDraft] = useState(false);
  const [showVoiceSettings, setShowVoiceSettings] = useState(false);
  const [browserVoices, setBrowserVoices] = useState([]);
  const [backendVoices, setBackendVoices] = useState([]);
  const [ttsMode, setTtsMode] = useState('browser');
  const [browserVoiceId, setBrowserVoiceId] = useState('');
  const [backendVoiceId, setBackendVoiceId] = useState('');
  const [speechSpeed, setSpeechSpeed] = useState(1);
  const [browserVoiceCheckComplete, setBrowserVoiceCheckComplete] = useState(false);
  const composerInputRef = useRef(null);
  const pendingSubmittedDraftRef = useRef('');
  const settingsPanelRef = useRef(null);

  const getApiBaseUrl = useCallback(() => {
    if (import.meta.env.VITE_API_BASE_URL) {
      return import.meta.env.VITE_API_BASE_URL;
    }

    const protocol = window.location.protocol;
    const host = import.meta.env.VITE_API_HOST || `${window.location.hostname}:8000`;
    return `${protocol}//${host}`;
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined' || !window.speechSynthesis) {
      setBrowserVoices([]);
      setTtsMode('backend');
      setBrowserVoiceCheckComplete(true);
      return;
    }

    let settled = false;
    let fallbackTimer = null;

    const syncBrowserVoices = () => {
      const voices = window.speechSynthesis.getVoices().map((voice) => ({
        id: voice.voiceURI,
        name: voice.name,
        languages: voice.lang,
      }));
      setBrowserVoices(voices);

      if (voices.length > 0) {
        settled = true;
        setBrowserVoiceCheckComplete(true);
        if (fallbackTimer) {
          window.clearTimeout(fallbackTimer);
          fallbackTimer = null;
        }
      }
    };

    syncBrowserVoices();
    fallbackTimer = window.setTimeout(() => {
      if (!settled) {
        setBrowserVoiceCheckComplete(true);
      }
    }, 1200);
    window.speechSynthesis.addEventListener('voiceschanged', syncBrowserVoices);

    return () => {
      if (fallbackTimer) {
        window.clearTimeout(fallbackTimer);
      }
      window.speechSynthesis.removeEventListener('voiceschanged', syncBrowserVoices);
    };
  }, []);

  useEffect(() => {
    const loadBackendVoices = async () => {
      try {
        const response = await fetch(`${getApiBaseUrl()}/tts/voices`);
        if (!response.ok) {
          throw new Error('Failed to load backend voices');
        }

        const data = await response.json();
        setBackendVoices(data.voices || []);
        setBackendVoiceId(data.default_voice_id || '');
      } catch (loadError) {
        console.error(loadError);
        setBackendVoices([]);
      }
    };

    loadBackendVoices();
  }, [getApiBaseUrl]);

  useEffect(() => {
    if (browserVoices.length > 0) {
      setBrowserVoiceId((current) => current || browserVoices[0].id);
      setTtsMode((current) => (current === 'backend' ? current : 'browser'));
      return;
    }

    if (browserVoiceCheckComplete) {
      setTtsMode('backend');
    }
  }, [browserVoices, browserVoiceCheckComplete]);

  useEffect(() => {
    if (!showVoiceSettings) {
      return;
    }

    const handleClickOutside = (event) => {
      if (settingsPanelRef.current && !settingsPanelRef.current.contains(event.target)) {
        setShowVoiceSettings(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [showVoiceSettings]);

  useEffect(() => {
    const input = composerInputRef.current;
    if (!input) {
      return;
    }

    input.style.height = 'auto';

    const computedStyle = window.getComputedStyle(input);
    const lineHeight = parseFloat(computedStyle.lineHeight);
    const paddingTop = parseFloat(computedStyle.paddingTop);
    const paddingBottom = parseFloat(computedStyle.paddingBottom);
    const maxHeight = lineHeight * 5 + paddingTop + paddingBottom;
    const nextHeight = Math.min(input.scrollHeight, maxHeight);

    input.style.height = `${nextHeight}px`;
    input.style.overflowY = input.scrollHeight > maxHeight ? 'auto' : 'hidden';
  }, [draftTranscript]);

  const handleTranscriptPreview = useCallback((text) => {
    if (text && !isDraftReady) {
      setDraftTranscript(text);
    }
  }, [isDraftReady]);

  const handleTranscriptReady = useCallback((text) => {
    pendingSubmittedDraftRef.current = '';
    setDraftTranscript(text || '');
    setIsDraftReady(Boolean(text));
    setIsSubmittingDraft(false);
  }, []);

  const handleResponse = useCallback((text) => {
    if (text) {
      setMessages((prev) => [
        ...prev,
        {
          sender: 'assistant',
          text,
          timestamp: new Date(),
        },
      ]);
    }
    pendingSubmittedDraftRef.current = '';
    setDraftTranscript('');
    setIsDraftReady(false);
    setIsSubmittingDraft(false);
  }, []);

  const handleStatusChange = useCallback((newStatus) => {
    setStatus(newStatus);
    if (newStatus !== 'error') {
      setError(null);
    }
  }, []);

  const handleError = useCallback((message) => {
    setIsSubmittingDraft(false);
    if (!draftTranscript.trim() && pendingSubmittedDraftRef.current) {
      setDraftTranscript(pendingSubmittedDraftRef.current);
      setIsDraftReady(true);
      pendingSubmittedDraftRef.current = '';
      setStatus('review');
    } else if (draftTranscript.trim()) {
      setIsDraftReady(true);
      setStatus('review');
    }
    setError(message);
  }, [draftTranscript]);

  const handleDraftChange = useCallback((event) => {
    setDraftTranscript(event.target.value);
    if (!event.target.value.trim()) {
      setIsDraftReady(false);
    }
  }, []);

  const handleSendDraft = useCallback(async () => {
    const cleanedTranscript = draftTranscript.trim();
    if (!cleanedTranscript) {
      return;
    }

    if (!wsService.isConnected()) {
      try {
        await wsService.connect();
      } catch (error) {
        setError(error.message || 'Failed to connect to the server.');
        return;
      }
    }

    setMessages((prev) => [
      ...prev,
      {
        sender: 'user',
        text: cleanedTranscript,
        timestamp: new Date(),
      },
    ]);
    pendingSubmittedDraftRef.current = cleanedTranscript;
    setDraftTranscript('');
    setIsSubmittingDraft(true);
    setIsDraftReady(false);
    setStatus('processing');
    wsService.submitTranscript(cleanedTranscript);
  }, [draftTranscript]);

  const handleComposerKeyDown = useCallback((event) => {
    if (event.key !== 'Enter' || event.shiftKey) {
      return;
    }

    event.preventDefault();
    if (!isSubmittingDraft && draftTranscript.trim()) {
      handleSendDraft();
    }
  }, [draftTranscript, handleSendDraft, isSubmittingDraft]);

  const clearConversation = () => {
    setMessages([]);
    setError(null);
    setStatus('idle');
    setDraftTranscript('');
    setIsDraftReady(false);
    setIsSubmittingDraft(false);
    if (wsService.isConnected()) {
      wsService.clearHistory();
    }
  };

  const getStatusText = () => {
    switch (status) {
      case 'recording':
        return 'Listening live';
      case 'processing':
        return 'Generating response';
      case 'review':
        return 'Review transcript';
      case 'listening':
        return 'Streaming audio';
      case 'disconnected':
        return 'Disconnected';
      case 'error':
        return 'Error';
      default:
        return 'Ready';
    }
  };

  const activeVoices = ttsMode === 'backend' ? backendVoices : browserVoices;
  const activeVoiceId = ttsMode === 'backend' ? backendVoiceId : browserVoiceId;

  const handleToggleVoiceSource = useCallback((event) => {
    const nextMode = event.target.checked ? 'backend' : 'browser';
    if (nextMode === 'browser' && browserVoices.length === 0) {
      return;
    }
    setTtsMode(nextMode);
  }, [browserVoices.length]);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <div className="brand-mark">VC</div>
          <div>
            <p className="brand-label">Voice Chatbot</p>
            <h1>Assistant</h1>
          </div>
        </div>
        <button className="sidebar-action" onClick={clearConversation} type="button">
          New chat
        </button>
      </aside>

      <div className="chat-shell">
        <header className="chat-header">
          <div>
            <p className="chat-title">Assistant</p>
            <p className="chat-subtitle">Voice chat</p>
          </div>
          <div className="header-controls">
            <div className={`status-pill status-${status}`}>
              <span className="status-dot" />
              {getStatusText()}
            </div>
            <div className="settings-wrap" ref={settingsPanelRef}>
              <button
                className="settings-button"
                type="button"
                onClick={() => setShowVoiceSettings((current) => !current)}
              >
                Voice
              </button>
              {showVoiceSettings && (
                <div className="settings-panel">
                  <label className="settings-toggle">
                    <span>Voice source</span>
                    <span className="settings-toggle-control">
                      <span className={`settings-toggle-label ${ttsMode === 'browser' ? 'active' : ''}`}>
                        Browser
                      </span>
                      <button
                        className={`settings-switch ${ttsMode === 'backend' ? 'backend' : 'frontend'}`}
                        type="button"
                        role="switch"
                        aria-checked={ttsMode === 'backend'}
                        aria-label="Toggle between browser and server voice"
                        onClick={() =>
                          handleToggleVoiceSource({
                            target: { checked: ttsMode !== 'backend' },
                          })
                        }
                      >
                        <span className="settings-switch-thumb" />
                      </button>
                      <span className={`settings-toggle-label ${ttsMode === 'backend' ? 'active' : ''}`}>
                        Server
                      </span>
                    </span>
                  </label>
                  <label className="settings-field">
                    <span>Voice</span>
                    <select
                      className="settings-select"
                      value={activeVoiceId}
                      onChange={(event) => {
                        if (ttsMode === 'backend') {
                          setBackendVoiceId(event.target.value);
                        } else {
                          setBrowserVoiceId(event.target.value);
                        }
                      }}
                    >
                      {activeVoices.length === 0 && <option value="">No voices available</option>}
                      {activeVoices.map((voice) => (
                        <option key={voice.id} value={voice.id}>
                          {voice.name}{voice.languages ? ` (${voice.languages})` : ''}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="settings-field">
                    <span>Speech speed</span>
                    <input
                      className="settings-range"
                      type="range"
                      min="0.5"
                      max="2"
                      step="0.1"
                      value={speechSpeed}
                      onChange={(event) => setSpeechSpeed(Number(event.target.value))}
                    />
                    <span className="settings-value">{speechSpeed.toFixed(1)}x</span>
                  </label>
                </div>
              )}
            </div>
          </div>
        </header>

        {error && <div className="error-banner">{error}</div>}

        <main className="chat-main">
          <ChatWindow messages={messages} status={status} />
        </main>

        <footer className="composer-shell">
          <div className={`composer ${isDraftReady ? 'reviewing' : ''}`}>
            <textarea
              ref={composerInputRef}
              className="composer-input"
              value={draftTranscript}
              onChange={handleDraftChange}
              onKeyDown={handleComposerKeyDown}
              placeholder="Speak with the mic, edit the transcript here, then send."
              rows={1}
            />
            <div className="composer-actions">
              <div className="composer-meta">
                <span className="composer-hint">
                  {isDraftReady
                    ? 'Ready to send'
                    : status === 'recording'
                      ? 'Recording'
                      : 'Enter to send'}
                </span>
              </div>
              <div className="composer-buttons">
                <VoiceRecorder
                  onTranscriptPreview={handleTranscriptPreview}
                  onTranscriptReady={handleTranscriptReady}
                  onResponse={handleResponse}
                  onStatusChange={handleStatusChange}
                  onError={handleError}
                  ttsMode={ttsMode}
                  selectedVoiceId={activeVoiceId}
                  speechSpeed={speechSpeed}
                  disabled={isSubmittingDraft}
                />
                <button
                  className="composer-send"
                  onClick={handleSendDraft}
                  disabled={!draftTranscript.trim() || isSubmittingDraft}
                  type="button"
                >
                  {isSubmittingDraft ? 'Sending' : 'Send'}
                </button>
              </div>
            </div>
          </div>
        </footer>
      </div>
    </div>
  );
}

export default App;
