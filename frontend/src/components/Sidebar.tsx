import type { DocumentInfo, Health } from '../api/types'
import DocumentList from './DocumentList'
import StatusBar from './StatusBar'
import UploadZone from './UploadZone'

interface SidebarProps {
  health: Health | null
  online: boolean
  documents: DocumentInfo[]
  uploading: boolean
  deletingId: string | null
  onFiles: (files: File[]) => void
  onPreview: (doc: DocumentInfo) => void
  onDelete: (doc: DocumentInfo) => void
}

export default function Sidebar({
  health,
  online,
  documents,
  uploading,
  deletingId,
  onFiles,
  onPreview,
  onDelete,
}: SidebarProps) {
  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <span className="logo">RAG Studio</span>
        <span className="badge">v3.0 · React+TS</span>
      </div>
      <StatusBar health={health} online={online} />
      <div className="sidebar-content">
        <UploadZone uploading={uploading} onFiles={onFiles} />
        <DocumentList
          documents={documents}
          onPreview={onPreview}
          onDelete={onDelete}
          deletingId={deletingId}
        />
      </div>
    </aside>
  )
}
