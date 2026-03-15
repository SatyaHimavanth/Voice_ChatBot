/**
 * WebSocket service for communicating with the backend
 */

class WebSocketService {
  constructor() {
    this.ws = null;
    this.sessionId = null;
    this.listeners = new Map();
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 5;
    this.reconnectDelay = 1000;
  }

  /**
   * Connect to the WebSocket server
   * @param {string} sessionId - Session identifier
   * @returns {Promise<boolean>} - Success status
   */
  async connect(sessionId = 'default') {
    return new Promise((resolve, reject) => {
      try {
        // Determine WebSocket URL based on current location
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const host = import.meta.env.VITE_WS_HOST || `${window.location.hostname}:8000`;
        const wsUrl = `${protocol}//${host}/ws/voice/base64`;

        console.log(`Connecting to WebSocket: ${wsUrl}`);
        this.ws = new WebSocket(wsUrl);
        this.sessionId = sessionId;

        this.ws.onopen = () => {
          console.log('WebSocket connected');
          this.reconnectAttempts = 0;

          // Send init message
          this.send({
            type: 'init',
            session_id: sessionId
          });

          resolve(true);
        };

        this.ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            this.handleMessage(data);
          } catch (error) {
            console.error('Failed to parse WebSocket message:', error);
          }
        };

        this.ws.onerror = (error) => {
          console.error('WebSocket error:', error);
          this.emit('error', { message: 'WebSocket error occurred' });
        };

        this.ws.onclose = (event) => {
          console.log('WebSocket closed:', event.code, event.reason);
          this.emit('disconnected', { code: event.code, reason: event.reason });

          // Attempt reconnection if not intentionally closed
          if (event.code !== 1000 && this.reconnectAttempts < this.maxReconnectAttempts) {
            this.attemptReconnect();
          }
        };

      } catch (error) {
        console.error('Failed to connect WebSocket:', error);
        reject(error);
      }
    });
  }

  /**
   * Attempt to reconnect to the WebSocket server
   */
  attemptReconnect() {
    this.reconnectAttempts++;
    console.log(`Attempting to reconnect (${this.reconnectAttempts}/${this.maxReconnectAttempts})...`);

    setTimeout(() => {
      this.connect(this.sessionId).catch(() => {
        // Reconnection will be attempted again by onclose if needed
      });
    }, this.reconnectDelay * this.reconnectAttempts);
  }

  /**
   * Send a message through the WebSocket
   * @param {Object} data - Data to send
   */
  send(data) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
    } else {
      console.warn('WebSocket not connected');
    }
  }

  /**
   * Send an audio chunk to the server
   * @param {ArrayBuffer|Uint8Array|Int16Array} audioData - Audio data
   */
  sendAudioChunk(audioData) {
    // Convert to base64
    let base64;
    if (audioData instanceof Int16Array) {
      // Convert Int16Array to base64
      const bytes = new Uint8Array(audioData.buffer);
      base64 = this.arrayBufferToBase64(bytes);
    } else if (audioData instanceof ArrayBuffer) {
      base64 = this.arrayBufferToBase64(new Uint8Array(audioData));
    } else if (audioData instanceof Uint8Array) {
      base64 = this.arrayBufferToBase64(audioData);
    } else {
      console.error('Invalid audio data type');
      return;
    }

    this.send({
      type: 'audio_chunk',
      data: base64
    });
  }

  /**
   * Convert ArrayBuffer to base64 string
   * @param {Uint8Array} buffer - Buffer to convert
   * @returns {string} - Base64 string
   */
  arrayBufferToBase64(buffer) {
    let binary = '';
    const bytes = new Uint8Array(buffer);
    const len = bytes.byteLength;
    for (let i = 0; i < len; i++) {
      binary += String.fromCharCode(bytes[i]);
    }
    return btoa(binary);
  }

  /**
   * Handle incoming WebSocket messages
   * @param {Object} data - Message data
   */
  handleMessage(data) {
    console.log('Received message:', data.type);

    switch (data.type) {
      case 'ready':
        this.emit('ready', data);
        break;

      case 'transcript_preview':
        this.emit('transcript_preview', data);
        break;

      case 'transcript_ready':
        this.emit('transcript_ready', data);
        break;

      case 'transcript':
        this.emit('transcript', data);
        break;

      case 'response':
        this.emit('response', data);
        break;

      case 'error':
        this.emit('error', data);
        break;

      case 'listening':
        this.emit('listening', data);
        break;

      case 'history_cleared':
        this.emit('history_cleared', data);
        break;

      default:
        console.warn('Unknown message type:', data.type);
    }
  }

  /**
   * Subscribe to WebSocket events
   * @param {string} event - Event name
   * @param {Function} callback - Callback function
   */
  on(event, callback) {
    if (!this.listeners.has(event)) {
      this.listeners.set(event, []);
    }
    this.listeners.get(event).push(callback);
  }

  /**
   * Unsubscribe from WebSocket events
   * @param {string} event - Event name
   * @param {Function} callback - Callback function to remove
   */
  off(event, callback) {
    if (this.listeners.has(event)) {
      const callbacks = this.listeners.get(event);
      const index = callbacks.indexOf(callback);
      if (index > -1) {
        callbacks.splice(index, 1);
      }
    }
  }

  /**
   * Emit an event to all listeners
   * @param {string} event - Event name
   * @param {Object} data - Event data
   */
  emit(event, data) {
    if (this.listeners.has(event)) {
      this.listeners.get(event).forEach(callback => callback(data));
    }
  }

  /**
   * Send stop signal to force processing
   */
  sendStop() {
    this.send({
      type: 'stop'
    });
  }

  /**
   * Submit a reviewed transcript for LLM processing
   * @param {string} text - Reviewed transcript text
   */
  submitTranscript(text) {
    this.send({
      type: 'submit_transcript',
      text
    });
  }

  /**
   * Clear conversation history
   */
  clearHistory() {
    this.send({
      type: 'clear_history'
    });
  }

  /**
   * Disconnect from the WebSocket server
   */
  disconnect() {
    if (this.ws) {
      this.ws.close(1000, 'Client disconnecting');
      this.ws = null;
    }
    this.sessionId = null;
    this.listeners.clear();
  }

  /**
   * Check if WebSocket is connected
   * @returns {boolean}
   */
  isConnected() {
    return this.ws && this.ws.readyState === WebSocket.OPEN;
  }
}

// Export singleton instance
const wsService = new WebSocketService();
export default wsService;
