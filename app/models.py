from pydantic import BaseModel
from typing import List, Optional


class QueryRequest(BaseModel):
    question: str
    top_k: int = 5


class QueryResponse(BaseModel):
    answer: str
    sources: List[dict]
    tokens_used: int


class DocumentResponse(BaseModel):
    filename: str
    pages: int
    chunks: int
    status: str


class ChatHistory(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: Optional[List[ChatHistory]] = []
    top_k: int = 5


class ChatResponse(BaseModel):
    answer: str
    sources: list
