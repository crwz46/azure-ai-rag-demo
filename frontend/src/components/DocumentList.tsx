import type { DocumentInfo } from '../api/types'

interface DocumentListProps {
  documents: DocumentInfo[]
  onPreview: (doc: DocumentInfo) => void
  onDelete: (doc: DocumentInfo) => void
  deletingId: string | null
}

export default function DocumentList({ documents, onPreview, onDelete, deletingId }: DocumentListProps) {
  return (
    <div className="doc-list">
      <div className="doc-list-title">
        <span>Documents</span>
        <span>{documents.length}</span>
      </div>

      {documents.length === 0 && (
        <div className="empty-state">
          No documents yet.
          <br />
          Drop a file to start.
        </div>
      )}

      {documents.map((doc) => (
        <div key={doc.id} className="doc-item">
          <button type="button" className="doc-main" onClick={() => onPreview(doc)}>
            <div className="name" title={doc.filename}>
              {doc.filename}
            </div>
            <div className="meta">
              {doc.chunks} chunks · {doc.size_kb} KB
            </div>
          </button>
          <button
            type="button"
            className="del-btn"
            title="Delete"
            disabled={deletingId === doc.id}
            onClick={() => onDelete(doc)}
          >
            {deletingId === doc.id ? '…' : '×'}
          </button>
        </div>
      ))}
    </div>
  )
}
