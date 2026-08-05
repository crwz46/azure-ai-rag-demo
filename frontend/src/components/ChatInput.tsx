import { useEffect, useRef, useState } from 'react'

interface ChatInputProps {
  streaming: boolean
  onSend: (message: string) => void
}

export default function ChatInput({ streaming, onSend }: ChatInputProps) {
  const [value, setValue] = useState('')
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (!streaming) inputRef.current?.focus()
  }, [streaming])

  const submit = () => {
    const text = value.trim()
    if (!text || streaming) return
    setValue('')
    onSend(text)
  }

  return (
    <div className="chat-input-area">
      <div className="chat-input-row">
        <input
          ref={inputRef}
          type="text"
          value={value}
          placeholder="Ask anything about your documents…"
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && submit()}
        />
        <button
          type="button"
          className="send-btn"
          onClick={submit}
          disabled={streaming || !value.trim()}
          aria-label="Send"
        >
          {streaming ? '•' : '→'}
        </button>
      </div>
    </div>
  )
}
