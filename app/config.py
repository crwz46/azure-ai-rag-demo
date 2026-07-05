from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    ollama_host: str = "http://localhost:11434"
    llm_model: str = "llama3.2"
    embedding_model: str = "nomic-embed-text"

    chroma_path: str = "./data/chromadb"
    collection_name: str = "rag-demo"

    max_document_size_mb: int = 10
    chunk_size: int = 1000
    chunk_overlap: int = 200


settings = Settings()
