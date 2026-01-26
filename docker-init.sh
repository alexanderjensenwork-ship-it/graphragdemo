#!/bin/bash
# Initialize Ollama with required model for bundled setup

echo "Ensuring Ollama container is running..."
docker-compose -f docker-compose.yml -f docker-compose.ollama.yml up -d

echo "Waiting for Ollama to be ready..."
sleep 5

echo "Pulling ibm/granite-docling model..."
docker exec ollama-server ollama pull ibm/granite-docling:latest

echo "Model ready! Running conversion..."
docker-compose -f docker-compose.yml -f docker-compose.ollama.yml run --rm docling

echo "Done! Check ./output/ for results."
