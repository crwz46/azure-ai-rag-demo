#!/bin/bash
set -e

echo "=== Azure AI RAG Demo - Setup Script ==="
echo ""

# Check Azure CLI
if ! command -v az &> /dev/null; then
    echo "Installing Azure CLI..."
    curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash
fi

echo "Logging in to Azure..."
az login --use-device-code

# Variables
RESOURCE_GROUP="rg-rag-demo"
LOCATION="eastus"
OPENAI_NAME="openai-rag-demo"
SEARCH_NAME="search-rag-demo"

echo ""
echo "Creating resource group: $RESOURCE_GROUP"
az group create --name $RESOURCE_GROUP --location $LOCATION

echo ""
echo "Creating Azure OpenAI service..."
az cognitiveservices account create \
    --name $OPENAI_NAME \
    --resource-group $RESOURCE_GROUP \
    --kind OpenAI \
    --sku S0 \
    --location $LOCATION

echo ""
echo "Deploying GPT-4o model..."
az cognitiveservices account deployment create \
    --name $OPENAI_NAME \
    --resource-group $RESOURCE_GROUP \
    --deployment-name gpt-4o \
    --model-name gpt-4o \
    --model-version "2024-08-06" \
    --model-format OpenAI \
    --sku-name "Standard" \
    --sku-capacity 10

echo ""
echo "Deploying text-embedding-ada-002..."
az cognitiveservices account deployment create \
    --name $OPENAI_NAME \
    --resource-group $RESOURCE_GROUP \
    --deployment-name text-embedding-ada-002 \
    --model-name text-embedding-ada-002 \
    --model-version "2" \
    --model-format OpenAI \
    --sku-name "Standard" \
    --sku-capacity 10

echo ""
echo "Creating Azure AI Search service..."
az search service create \
    --name $SEARCH_NAME \
    --resource-group $RESOURCE_GROUP \
    --sku Basic \
    --location $LOCATION

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Next steps:"
echo "1. Get API keys from Azure Portal"
echo "2. Copy .env.example to .env and fill in values"
echo "3. Run: docker-compose up"
