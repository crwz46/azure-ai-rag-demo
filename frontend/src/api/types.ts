export interface Health {
  status: string
  llm: string
  embedding: string
  documents: number
  sessions: number
}

export interface DocumentInfo {
  id: string
  filename: string
  pages: number
  chunks: number
  date_added: string
  size_kb: number
}

export interface DocumentsResponse {
  count: number
  documents: DocumentInfo[]
}

export interface DocumentResponse {
  id: string
  filename: string
  pages: number
  chunks: number
  status: string
}

export interface DeleteResponse {
  status: string
  filename: string
  chunks_removed: number
}

export interface ChunkInfo {
  id: string
  content: string
  score?: number
}

export interface ChunksResponse {
  id: string
  filename: string
  total_chunks: number
  chunks: ChunkInfo[]
}

export interface ChatHistory {
  role: 'user' | 'assistant' | 'system'
  content: string
}

export interface ChatRequest {
  message: string
  history: ChatHistory[]
  top_k: number
}

export interface Source {
  filename: string
  score: number
}

export interface ChatResponse {
  answer: string
  sources: Source[]
}

export type StreamEvent =
  | { type: 'sources'; sources: Source[] }
  | { type: 'token'; content: string }
  | { type: 'done'; full: string }
  | { type: 'error'; content: string }

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: Source[]
  streaming?: boolean
  error?: boolean
}
