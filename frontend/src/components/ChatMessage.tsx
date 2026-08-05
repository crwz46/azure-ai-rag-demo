import type { Message } from '../api/types'
import Markdown from './Markdown'

export default function ChatMessage({ message }: { message: Message }) {
  const isUser = message.role === 'user'

  return (
    <div className={`msg ${isUser ? 'user' : 'assistant'}`}>
      <div className="avatar">{isUser ? 'U' : 'AI'}</div>
      <div className="bubble">
        {message.error ? (
          <p className="error-text">Error: {message.content}</p>
        ) : message.streaming && !message.content ? (
          <div className="thinking-dots" aria-label="Thinking">
            <span />
            <span />
            <span />
          </div>
        ) : (
          <>
            <Markdown content={message.content} />
            {message.sources && message.sources.length > 0 && (
              <div className="sources">
                {message.sources.map((s, i) => (
                  <span key={`${s.filename}-${i}`} className="sources-badge">
                    {s.filename} ({s.score.toFixed(3)})
                  </span>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
