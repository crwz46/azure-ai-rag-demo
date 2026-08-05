import { useRef, useState, type DragEvent } from 'react'

const ACCEPTED = ['.pdf', '.docx', '.txt']

interface UploadZoneProps {
  uploading: boolean
  onFiles: (files: File[]) => void
}

export default function UploadZone({ uploading, onFiles }: UploadZoneProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const handleDrop = (e: DragEvent) => {
    e.preventDefault()
    setDragging(false)
    const files = Array.from(e.dataTransfer.files).filter((f) =>
      ACCEPTED.some((ext) => f.name.toLowerCase().endsWith(ext)),
    )
    if (files.length) onFiles(files)
  }

  return (
    <>
      <div
        className={`drop-zone ${dragging ? 'dragover' : ''} ${uploading ? 'busy' : ''}`}
        onClick={() => !uploading && inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
      >
        <div className="drop-zone-icon">{uploading ? '…' : '+'}</div>
        <div className="drop-zone-text">{uploading ? 'Indexing…' : 'Upload PDF, DOCX, or TXT'}</div>
        <div className="drop-zone-hint">Click or drop files here (max 10MB)</div>
      </div>
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED.join(',')}
        multiple
        hidden
        onChange={(e) => {
          const files = e.target.files ? Array.from(e.target.files) : []
          if (files.length) onFiles(files)
          e.target.value = ''
        }}
      />
    </>
  )
}
