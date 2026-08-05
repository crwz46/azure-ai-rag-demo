import type { Health } from '../api/types'

interface StatusBarProps {
  health: Health | null
  online: boolean
}

export default function StatusBar({ health, online }: StatusBarProps) {
  return (
    <div className="status-bar">
      <span title="Ollama LLM">
        <span className={`dot ${online ? 'dot-on' : 'dot-off'}`} />
        <span>{health ? health.llm : online ? 'Ollama' : 'Offline'}</span>
      </span>
      <span title="Embedding model">{health ? health.embedding : '—'}</span>
      <span title="Documents">{health ? `${health.documents} docs` : '0 docs'}</span>
      <span title="Sessions">{health ? `${health.sessions} sessions` : '—'}</span>
    </div>
  )
}
