import json
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel


class QueryRequest(BaseModel):
    question: str
    top_k: int = 5


class QueryResponse(BaseModel):
    answer: str
    sources: list[dict]
    tokens_used: int


class DocumentResponse(BaseModel):
    id: str
    filename: str
    pages: int
    chunks: int
    status: str


class DocumentInfo(BaseModel):
    id: str
    filename: str
    pages: int
    chunks: int
    date_added: str
    size_kb: int


class DeleteResponse(BaseModel):
    status: str
    filename: str
    chunks_removed: int


class ChunkInfo(BaseModel):
    id: str
    content: str
    score: Optional[float] = None


class ChunksResponse(BaseModel):
    id: str
    filename: str
    total_chunks: int
    chunks: list[ChunkInfo]


class ChatHistory(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: Optional[list[ChatHistory]] = []
    top_k: int = 5


class ChatResponse(BaseModel):
    answer: str
    sources: list[dict]


class SessionResponse(BaseModel):
    session_id: str
    created_at: str


class CustomJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)
