import { useCallback, useEffect, useRef, useState } from 'react'
import { streamChat } from '../api/client'
import type { Message } from '../api/types'
import ChatInput from './ChatInput'
import ChatMessage from './ChatMessage'

const WELCOME: Message = {
  id: 'welcome',
  role: 'assistant',
  content:
    'Upload a document to get started, then ask me anything about it.\n\nSupports **PDF**, **DOCX**, and **TXT** files.',
}

export default function ChatPanel() {
  const [messages, setMessages] = useState<Message[]>([WELCOME])
  const [streaming, setStreaming] = useState(false)
  const abortRef = useRef<AbortController | null>(null)
  const scrollRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight })
  }, [messages])

  useEffect(() => () => abortRef.current?.abort(), [])

  const clearChat = useCallback(() => {
    abortRef.current?.abort()
    setMessages([
      { ...WELCOME, id: crypto.randomUUID(), content: 'Chat cleared. Ask me anything about your documents.' },
    ])
  }, [])

  const send = useCallback(
    async (text: string) => {
      const history: Message[] = messages.filter((m) => m.id !== 'welcome' && !m.streaming)
      const historyPayload = history.map((m) => ({ role: m.role, content: m.content }))

      const userMsg: Message = { id: crypto.randomUUID(), role: 'user', content: text }
      const assistantId = crypto.randomUUID()
      const assistantMsg: Message = { id: assistantId, role: 'assistant', content: '', streaming: true }

      setMessages((prev) => [...prev, userMsg, assistantMsg])
      setStreaming(true)
      const controller = new AbortController()
      abortRef.current = controller

      try {
        await streamChat(
          { message: text, history: historyPayload, top_k: 5 },
          (event) => {
            if (event.type === 'sources') {
              setMessages((prev) =>
                prev.map((m) => (m.id === assistantId ? { ...m, sources: event.sources } : m)),
              )
            } else if (event.type === 'token') {
              setMessages((prev) =>
                prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + event.content } : m)),
              )
            } else if (event.type === 'error') {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId
                    ? { ...m, content: event.content, streaming: false, error: true }
                    : m,
                ),
              )
            }
          },
          controller.signal,
        )
        setMessages((prev) => prev.map((m) => (m.id === assistantId ? { ...m, streaming: false } : m)))
      } catch (e) {
        if (!controller.signal.aborted) {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, content: e instanceof Error ? e.message : String(e), streaming: false, error: true }
                : m,
            ),
          )
        }
      } finally {
        setStreaming(false)
        abortRef.current = null
      }
    },
    [messages],
  )

  return (
    <div className="main">
      <div className="chat-header">
        <h2>Chat</h2>
        <div className="actions">
          <button type="button" onClick={clearChat} disabled={streaming}>
            Clear
          </button>
        </div>
      </div>
      <div className="chat-messages" ref={scrollRef}>
        {messages.map((m) => (
          <ChatMessage key={m.id} message={m} />
        ))}
      </div>
      <ChatInput streaming={streaming} onSend={send} />
    </div>
  )
}
