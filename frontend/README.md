# RAG Studio Frontend — React 19 + TypeScript + Vite

ChatGPT-style UI for the RAG Studio backend. Streams answers token-by-token via SSE, renders markdown, manages document uploads and chunk previews.

## Scripts

| Command | Description |
|---------|-------------|
| `npm run dev` | Dev server at http://localhost:5173 (proxies API calls to http://localhost:8000) |
| `npm run build` | Type-check (`tsc -b`) + production build to `dist/` |
| `npm run lint` | Oxlint |
| `npm run preview` | Preview the production build |

## Structure

```
src/
├── api/
│   ├── types.ts     # TS types mirroring the FastAPI Pydantic models
│   └── client.ts    # typed fetch wrapper + SSE stream parser
├── components/
│   ├── Sidebar.tsx      # logo, status bar, upload zone, doc list
│   ├── StatusBar.tsx    # Ollama/embedding/doc/session health
│   ├── UploadZone.tsx   # click + drag & drop upload
│   ├── DocumentList.tsx # indexed documents
│   ├── ChunksModal.tsx  # per-document chunk preview
│   ├── ChatPanel.tsx    # message state + SSE streaming logic
│   ├── ChatMessage.tsx  # single message bubble
│   ├── ChatInput.tsx    # input + send button
│   └── Markdown.tsx     # react-markdown + GFM + code copy buttons
└── App.tsx
```

## How streaming works

`POST /chat/stream` returns `text/event-stream`. `client.ts` reads the body with a `ReadableStream` reader, splits on `data: ` lines, and dispatches typed events:

- `sources` → citation badges
- `token` → appends to the assistant bubble
- `done` → finalizes the message
- `error` → shows the error in the bubble

See `src/api/client.ts:streamChat` and `src/components/ChatPanel.tsx`.
