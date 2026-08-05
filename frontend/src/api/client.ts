import type {
  ChatHistory,
  ChatRequest,
  ChatResponse,
  ChunksResponse,
  DeleteResponse,
  DocumentResponse,
  DocumentsResponse,
  Health,
  StreamEvent,
} from './types'

const BASE_URL = (import.meta.env.VITE_API_BASE as string | undefined) ?? ''

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { detail?: string } | null
    throw new Error(body?.detail ?? `HTTP ${res.status}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => fetch(`${BASE_URL}/health`).then((r) => handle<Health>(r)),

  listDocuments: () => fetch(`${BASE_URL}/documents`).then((r) => handle<DocumentsResponse>(r)),

  ingest(file: File): Promise<DocumentResponse> {
    const form = new FormData()
    form.append('file', file)
    return fetch(`${BASE_URL}/ingest`, { method: 'POST', body: form }).then((r) => handle<DocumentResponse>(r))
  },

  getChunks(docId: string) {
    return fetch(`${BASE_URL}/documents/${encodeURIComponent(docId)}/chunks`).then((r) => handle<ChunksResponse>(r))
  },

  deleteDocument(docId: string) {
    return fetch(`${BASE_URL}/documents/${encodeURIComponent(docId)}`, { method: 'DELETE' }).then((r) =>
      handle<DeleteResponse>(r),
    )
  },

  chat(req: ChatRequest) {
    return fetch(`${BASE_URL}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
    }).then((r) => handle<ChatResponse>(r))
  },
}

export async function streamChat(
  req: Omit<ChatRequest, 'history'> & { history: ChatHistory[] },
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${BASE_URL}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
    signal,
  })

  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { detail?: string } | null
    throw new Error(body?.detail ?? `HTTP ${res.status}`)
  }

  if (!res.body) throw new Error('Streaming not supported')

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() ?? ''
    for (const line of lines) {
      const trimmed = line.trim()
      if (!trimmed.startsWith('data: ')) continue
      const jsonStr = trimmed.slice(6).trim()
      if (!jsonStr) continue
      try {
        const event = JSON.parse(jsonStr) as StreamEvent
        if (event.type === 'token') {
          onEvent(event)
        } else if (event.type === 'sources') {
          onEvent(event)
        } else if (event.type === 'done') {
          onEvent(event)
        } else if (event.type === 'error') {
          onEvent(event)
        }
      } catch {
        // skip malformed SSE lines
      }
    }
  }
}
