# Docling Graph Integration Guide

## Architecture Overview

The Docling Graph integration provides a complete document processing pipeline:

```
PDF Files
    ↓
[Docling Service] → DOCTAGS XML
    ↓
[Docling Graph] → Knowledge Graph (JSON/Cypher/HTML)
    ↓
[API Server] → REST endpoints for integration
```

## Services

### 1. Docling Service
**Purpose**: Convert PDFs to structured DOCTAGS XML format
- Extracts text, layout, images (stubified)
- Uses VLM pipeline with Ollama
- Output: DOCTAGS XML files

### 2. Docling Graph Service
**Purpose**: Ingest Docling XML and create knowledge graphs
- Extracts structured data using Pydantic templates
- Builds NetworkX directed graphs
- Exports: JSON, Cypher (Neo4j), HTML visualizations

### 3. API Server
**Purpose**: Provide HTTP endpoints for orchestration
- RESTful API for document processing
- Supports full pipeline execution
- Background task processing
- Status monitoring

## Quick Start

### Option 1: Full Stack with All Services

```bash
# Start all services (Ollama + Docling + Graph + API)
docker-compose -f docker-compose.services.yml up -d

# Wait for Ollama to be ready
sleep 10

# Pull the model
docker exec ollama-server ollama pull ibm/granite-docling:latest

# Run full pipeline via API
curl -X POST http://localhost:5000/pipeline

# Check status
curl http://localhost:5000/status
```

### Option 2: Step by Step

```bash
# Start Ollama only
docker-compose -f docker-compose.ollama.yml up -d

# Convert PDFs
docker-compose -f docker-compose.services.yml run --rm docling

# Generate knowledge graphs
docker-compose -f docker-compose.services.yml run --rm docling-graph

# Start API server separately
docker-compose -f docker-compose.services.yml up -d api
```

## API Endpoints

### Health & Status
```bash
# Health check
curl http://localhost:5000/health
# Response: {"status": "healthy"}

# Configuration
curl http://localhost:5000/config

# Processing status
curl http://localhost:5000/status

# List outputs
curl http://localhost:5000/output
```

### Document Processing

```bash
# Convert PDFs to Docling format
curl -X POST http://localhost:5000/convert

# Ingest XML to knowledge graphs
curl -X POST http://localhost:5000/ingest

# Run full pipeline (PDF → XML → Graph)
curl -X POST http://localhost:5000/pipeline
```

### Interactive Documentation

```
Swagger UI:  http://localhost:5000/docs
ReDoc:       http://localhost:5000/redoc
```

## Output Files

### From Docling Service
```
output/
├── document_name.xml              # DOCTAGS XML
├── document_name.md               # Markdown
└── conversion_summary.json
```

### From Docling Graph Service
```
output/
├── document_name_graph.json        # NetworkX graph (JSON)
├── document_name_graph.cypher      # Neo4j Cypher statements
├── document_name_graph.html        # Interactive visualization
└── graph_ingestion_summary.json
```

## Pydantic Templates

Define your extraction schemas using Pydantic:

```python
from pydantic import BaseModel, Field

class ResearchPaper(BaseModel):
    """Schema for research paper extraction."""
    title: str = Field(description="Paper title")
    authors: list[str] = Field(description="Author names")
    abstract: str = Field(description="Paper abstract")
    keywords: list[str] = Field(description="Paper keywords")
    citations: list[str] = Field(default_factory=list)

class TechnicalDocument(BaseModel):
    """Schema for technical documents."""
    title: str
    sections: list[str]
    procedures: list[str]
    specifications: dict
    warnings: list[str]
```

## Neo4j Import

To import generated Cypher statements into Neo4j:

```bash
# Connect to Neo4j
cypher-shell -u neo4j -p password

# Execute Cypher file
:open output/document_name_graph.cypher
```

Or use the Neo4j Browser GUI:
1. Open Neo4j Browser (http://localhost:7687)
2. Copy content from `.cypher` file
3. Paste and execute in query editor

## Environment Variables

### Docling Service
```bash
OLLAMA_HOST=http://ollama:11434       # Ollama endpoint
PYTHONUNBUFFERED=1                    # Real-time logging
LOG_LEVEL=INFO                        # Logging level
```

### Docling Graph Service
```bash
INPUT_FOLDER=/app/data                # Input XML folder
OUTPUT_FOLDER=/app/output             # Output folder
GRAPH_OUTPUT_FORMAT=json,html,cypher  # Export formats
```

### API Server
```bash
API_HOST=0.0.0.0                      # Bind address
API_PORT=5000                         # Listen port
DOCLING_DATA_FOLDER=/app/data         # Data folder
DOCLING_OUTPUT_FOLDER=/app/output     # Output folder
```

## Advanced: Custom Templates

Create custom extraction templates in `src/templates/`:

```python
# src/templates/chemistry.py
from pydantic import BaseModel, Field

class Compound(BaseModel):
    """Chemical compound entity."""
    name: str = Field(description="Compound name")
    formula: str = Field(description="Chemical formula")
    properties: dict = Field(description="Physical properties")

class Reaction(BaseModel):
    """Chemical reaction schema."""
    reactants: list[Compound]
    products: list[Compound]
    conditions: str
    yield_percentage: float
```

Then reference in processing:

```bash
# Via environment
export TEMPLATE_TYPE=chemistry

# Via API
curl -X POST http://localhost:5000/ingest?template=chemistry
```

## Performance Tuning

### Memory Usage
```bash
# Increase Docker memory
docker-compose -f docker-compose.services.yml up -d --memory 8g
```

### GPU Support
```bash
# In docker-compose.services.yml, add to services:
runtime: nvidia
environment:
  NVIDIA_VISIBLE_DEVICES: all
  CUDA_VISIBLE_DEVICES: 0
```

### Batch Processing
For large document sets, use the API:

```python
import requests
import time

# Queue documents
for pdf in documents:
    response = requests.post(
        "http://localhost:5000/pipeline",
        json={"document": pdf}
    )
    print(f"Queued: {pdf}")

# Check status periodically
while True:
    status = requests.get("http://localhost:5000/status").json()
    if status['files_processed'] == len(documents):
        break
    time.sleep(5)
```

## Troubleshooting

### Model Not Found
```bash
docker exec ollama-server ollama pull ibm/granite-docling:latest
```

### API Connection Error
```bash
# Check if API is running
docker ps | grep docling-api

# View logs
docker-compose -f docker-compose.services.yml logs api
```

### Graph Generation Failed
```bash
# Check ingestion logs
docker-compose -f docker-compose.services.yml logs docling-graph

# Verify XML output exists
ls -la output/*.xml
```

### Out of Memory
```bash
# Reduce batch size in environment
export BATCH_SIZE=5

# Or process one document at a time
curl -X POST http://localhost:5000/convert
docker-compose -f docker-compose.services.yml run --rm docling-graph
```

## Integration Examples

### Python Client
```python
import requests
import json

api = "http://localhost:5000"

# Start pipeline
response = requests.post(f"{api}/pipeline")
print(f"Status: {response.json()}")

# Check results
status = requests.get(f"{api}/status").json()
print(f"Processed: {status}")

# Get outputs
outputs = requests.get(f"{api}/output").json()
print(f"Files: {outputs}")
```

### cURL Workflow
```bash
#!/bin/bash

# Add PDF to data folder
cp document.pdf ./data/

# Run pipeline
curl -X POST http://localhost:5000/pipeline
sleep 30

# Get results
curl http://localhost:5000/status | jq .

# List outputs
curl http://localhost:5000/output | jq .
```

### Docker Command Line
```bash
# Direct conversion
docker run --rm \
  -v $(pwd)/data:/app/data:ro \
  -v $(pwd)/output:/app/output:rw \
  --network host \
  graphragdemo-docling \
  python -m src.docling

# Direct ingestion
docker run --rm \
  -v $(pwd)/output:/app/output:rw \
  graphragdemo-docling \
  python -m src.docling_graph_ingest
```

## Next Steps

1. **Start services**: `docker-compose -f docker-compose.services.yml up -d`
2. **Add PDFs**: Copy documents to `./data/`
3. **Run pipeline**: `curl -X POST http://localhost:5000/pipeline`
4. **Visualize**: Open `output/document_name_graph.html`
5. **Import to Neo4j**: Load `.cypher` files (optional)

## Support

- API Docs: http://localhost:5000/docs
- GitHub: https://github.com/IBM/docling-graph
- Docling Docs: https://github.com/docling-project/docling
