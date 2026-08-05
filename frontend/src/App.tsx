import { useCallback, useEffect, useState } from 'react'
import { api } from './api/client'
import type { DocumentInfo, Health } from './api/types'
import ChatPanel from './components/ChatPanel'
import ChunksModal from './components/ChunksModal'
import Sidebar from './components/Sidebar'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [online, setOnline] = useState(false)
  const [documents, setDocuments] = useState<DocumentInfo[]>([])
  const [uploading, setUploading] = useState(false)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [previewDoc, setPreviewDoc] = useState<DocumentInfo | null>(null)
  const [toast, setToast] = useState<{ msg: string; error: boolean } | null>(null)

  const showToast = useCallback((msg: string, error = false) => {
    setToast({ msg, error })
  }, [])

  const refresh = useCallback(async () => {
    try {
      const data = await api.listDocuments()
      setDocuments(data.documents)
    } catch {
      // backend offline; keep last list
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    const loadHealth = async () => {
      try {
        const h = await api.health()
        if (cancelled) return
        setHealth(h)
        setOnline(true)
      } catch {
        if (cancelled) return
        setOnline(false)
      }
    }
    loadHealth()
    refresh()
    const id = setInterval(() => {
      loadHealth()
    }, 15000)
    return () => {
      cancelled = true
      clearInterval(id)
    }
  }, [refresh])

  useEffect(() => {
    if (!toast) return
    const id = setTimeout(() => setToast(null), 3000)
    return () => clearTimeout(id)
  }, [toast])

  const handleFiles = useCallback(
    async (files: File[]) => {
      setUploading(true)
      for (const file of files) {
        try {
          const res = await api.ingest(file)
          showToast(`Indexed: ${res.filename} (${res.chunks} chunks)`)
          void refresh()
        } catch (e) {
          showToast(e instanceof Error ? e.message : 'Upload failed', true)
        }
      }
      setUploading(false)
    },
    [refresh, showToast],
  )

  const handleDelete = useCallback(
    async (doc: DocumentInfo) => {
      if (!window.confirm('Delete this document?')) return
      setDeletingId(doc.id)
      try {
        const res = await api.deleteDocument(doc.id)
        showToast(`Deleted: ${res.filename}`)
        void refresh()
      } catch (e) {
        showToast(e instanceof Error ? e.message : 'Delete failed', true)
      } finally {
        setDeletingId(null)
      }
    },
    [refresh, showToast],
  )

  return (
    <div className="app">
      <Sidebar
        health={health}
        online={online}
        documents={documents}
        uploading={uploading}
        deletingId={deletingId}
        onFiles={handleFiles}
        onPreview={setPreviewDoc}
        onDelete={handleDelete}
      />
      <ChatPanel />
      <ChunksModal doc={previewDoc} onClose={() => setPreviewDoc(null)} />
      {toast && <div className={`toast ${toast.error ? 'toast-error' : ''}`}>{toast.msg}</div>}
    </div>
  )
}
