import { useEffect, useRef } from 'react';

function ChatWindow({ messages, status }) {
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, status]);

  return (
    <div className="chat-window">
      <div className="messages-container">
        {messages.length === 0 && (
          <div className="empty-state">
            <div className="empty-card">
              <p className="eyebrow">Assistant</p>
              <h2>Start a new conversation.</h2>
            </div>
          </div>
        )}

        {messages.map((message, index) => (
          <div
            key={index}
            className={`message-row ${message.sender === 'user' ? 'user' : 'assistant'}`}
          >
            <div className={`message ${message.sender === 'user' ? 'user' : 'assistant'}`}>
              <div className="message-content">
                <div className="message-text">{message.text}</div>
              </div>
              <div className="message-time">
                {new Date(message.timestamp).toLocaleTimeString([], {
                  hour: 'numeric',
                  minute: '2-digit',
                })}
              </div>
            </div>
          </div>
        ))}

        {status === 'processing' && (
          <div className="message-row assistant">
            <div className="message assistant pending">
              <div className="message-content">
                <div className="typing-indicator">
                  <span />
                  <span />
                  <span />
                </div>
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>
    </div>
  );
}

export default ChatWindow;
