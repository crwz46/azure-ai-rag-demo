import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { ChunkInfo, DocumentInfo } from '../api/types'

interface ChunksModalProps {
  doc: DocumentInfo | null
  onClose: () => void
}

export default function ChunksModal({ doc, onClose }: ChunksModalProps) {
  const [chunks, setChunks] = useState<ChunkInfo[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!doc) return
    setChunks(null)
    setError(null)
    let cancelled = false
    api
      .getChunks(doc.id)
      .then((res) => {
        if (!cancelled) setChunks(res.chunks)
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e))
      })
    return () => {
      cancelled = true
    }
  }, [doc])

  useEffect(() => {
    if (!doc) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [doc, onClose])

  if (!doc) return null

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal">
        <div className="modal-header">
          <h3>{doc.filename}</h3>
          <button type="button" className="close-btn" onClick={onClose} aria-label="Close">
            ×
          </button>
        </div>
        <div className="modal-body">
          {error && <div className="modal-error">{error}</div>}
          {!error && !chunks && <div className="modal-loading">Loading chunks…</div>}
          {!error &&
            chunks &&
            chunks.map((chunk, i) => (
              <div key={chunk.id} className="chunk-card">
                <div className="chunk-label">
                  Chunk {i + 1} of {chunks.length}
                </div>
                <pre className="chunk-content">{chunk.content}</pre>
              </div>
            ))}
        </div>
        {chunks && <div className="modal-footer">{chunks.length} chunks total</div>}
      </div>
    </div>
  )
}
