#!/bin/bash
set -e

echo "=== RAG Demo Setup ==="
echo ""

# Check Ollama
if ! command -v ollama &> /dev/null; then
    echo "Installing Ollama..."
    curl -fsSL https://ollama.com/install.sh | sh
fi

echo "Pulling LLM model (llama3.2)..."
ollama pull llama3.2

echo "Pulling embedding model (nomic-embed-text)..."
ollama pull nomic-embed-text

echo ""
echo "Installing Python dependencies..."
pip install -r requirements.txt

echo ""
echo "=== Setup Complete ==="
echo "Run: uvicorn app.main:app --host 0.0.0.0 --port 8000"
echo "Open: http://localhost:8000"
