# Multi-Service Architecture Guide

## Overview

The system now supports three specialized services working together:

```
┌─────────────────────────────────────────────────────────┐
│               REST API Server (Port 5000)               │
│  ─ Orchestrates pipeline execution                      │
│  ─ Provides HTTP endpoints for integrations             │
│  ─ Handles async background tasks                       │
└────────────┬────────────────────────────────┬───────────┘
             │                                │
         depends on                       depends on
             │                                │
    ┌────────▼────────┐            ┌─────────▼──────────┐
    │ Docling Service │            │ Ollama LLM Service │
    │ (PDF→XML)       │            │ (Inference Engine) │
    └────────┬────────┘            └───────────────────┘
             │
         processes
             │
    ┌────────▼──────────────────┐
    │ Docling Graph Service      │
    │ (XML→Knowledge Graph)      │
    │ ─ Extracts structured data │
    │ ─ Builds NetworkX graphs   │
    │ ─ Exports multiple formats │
    └───────────────────────────┘
```

## Service Responsibilities

### Docling Service
- **Input**: PDF files in `/app/data`
- **Process**: VLM-based document understanding
- **Output**: DOCTAGS XML format
- **Duration**: 4-5 seconds per page
- **Dependencies**: Ollama (for inference)

### Docling Graph Service
- **Input**: DOCTAGS XML files
- **Process**: Data extraction using Pydantic templates
- **Output**: JSON graphs, Cypher statements, HTML visualizations
- **Dependencies**: Docling (indirectly, via XML)
- **Runs After**: Docling service completion

### API Server
- **Input**: HTTP requests
- **Process**: Orchestrates other services, manages state
- **Output**: JSON responses, background task tracking
- **Port**: 5000
- **Always Running**: Yes (restart: unless-stopped)

### Ollama Service
- **Input**: Text/images for inference
- **Process**: LLM inference using granite-docling model
- **Output**: Structured responses
- **Port**: 11434
- **Always Running**: Yes (needed by Docling)

## Deployment Options

### Option 1: Full Stack (Recommended)
```bash
docker-compose -f docker-compose.services.yml up -d

# All 4 services running:
# - ollama-server (port 11434)
# - docling-converter
# - docling-graph-ingest
# - docling-api-server (port 5000)
```

**Use Case**: Development, testing, complete workflow

### Option 2: API-Only Mode
```bash
docker-compose -f docker-compose.services.yml up -d api

# Just the API server, calls to other services fail gracefully
# Useful for monitoring, status checks, future service additions
```

**Use Case**: Checking status, monitoring, API testing

### Option 3: Batch Processing
```bash
# Run services sequentially
docker-compose -f docker-compose.services.yml run --rm docling
docker-compose -f docker-compose.services.yml run --rm docling-graph

# Services run once and exit (restart: "no")
```

**Use Case**: Batch jobs, scheduled tasks, CI/CD pipelines

### Option 4: Mixed Mode (External Ollama)
```bash
# Use host Ollama for inference (faster, shared resources)
docker-compose -f docker-compose.yml up -d docling
docker-compose -f docker-compose.services.yml up -d docling-graph api

# Skip bundled Ollama, connect to host:11434
```

**Use Case**: Production, resource optimization, multi-tenant

## Service Interdependencies

```
API Server
  depends_on: ollama ✓
  depends_on: docling (indirectly via pipeline)
  depends_on: docling-graph (indirectly via pipeline)

Docling Service
  depends_on: ollama ✓ (for VLM inference)

Docling Graph Service
  depends_on: docling (indirectly, needs XML)

Ollama Service
  depends_on: none
  provides: LLM inference to Docling
```

## Data Flow

```
1. User uploads PDF to ./data/ folder
   ↓
2. API receives request: POST /pipeline
   ↓
3. Docling Service converts PDF → DOCTAGS XML
   │  - Calls Ollama for VLM processing
   │  - Outputs to /app/output/document.xml
   ↓
4. Docling Graph Service processes XML
   │  - Extracts structured data using templates
   │  - Builds knowledge graph (NetworkX)
   │  - Exports to JSON/Cypher/HTML
   ↓
5. Results available in ./output/
   │  - document.xml (Docling)
   │  - document_graph.json (Graph)
   │  - document_graph.cypher (Neo4j)
   │  - document_graph.html (Visualization)
   ↓
6. API returns status: "completed"
   ↓
7. User retrieves results via API or file system
```

## Volume Mounts

All services share the same volumes:

```
./data/              → /app/data (read-only)
./output/            → /app/output (read-write)
ollama_data/         → /root/.ollama (Ollama model cache)
```

**Important**: Services write to the same output folder sequentially.

## Network Communication

Services communicate via Docker network `docling_network`:

```
Docling Service  → Ollama:11434 ✓
API Server       → Docling Service (via subprocess)
API Server       → Docling Graph (via subprocess)
```

All services on bridge network with service-name DNS resolution.

## Health Checks

```
Ollama Service:
  Endpoint: http://ollama:11434/api/tags
  Interval: 30s
  Retries: 3
  
API Server:
  Endpoint: http://api:5000/health
  Interval: 10s
  Retries: 3
```

Docling services don't have health checks (batch jobs, exit on completion).

## Environment Variables

| Service | Variable | Value | Purpose |
|---------|----------|-------|---------|
| All | OLLAMA_HOST | http://ollama:11434 | LLM endpoint |
| All | PYTHONUNBUFFERED | 1 | Real-time logging |
| Docling Graph | GRAPH_OUTPUT_FORMAT | json,html,cypher | Export formats |
| API | API_HOST | 0.0.0.0 | Bind address |
| API | API_PORT | 5000 | Listen port |

## Scaling Strategies

### Horizontal Scaling
```yaml
services:
  docling-1:
    # First Docling instance
  docling-2:
    # Second Docling instance
  docling-3:
    # Third Docling instance
```

Use load balancer to distribute documents.

### Vertical Scaling
```bash
# Increase resource limits
docker-compose -f docker-compose.services.yml up -d --cpus 4 --memory 16g
```

### Async Processing with Job Queue
```python
# Future enhancement: Redis-based job queue
# Services consume from queue, process, push results
```

## Monitoring & Logging

### View All Logs
```bash
docker-compose -f docker-compose.services.yml logs -f
```

### Service-Specific Logs
```bash
docker-compose -f docker-compose.services.yml logs -f docling
docker-compose -f docker-compose.services.yml logs -f docling-graph
docker-compose -f docker-compose.services.yml logs -f api
docker-compose -f docker-compose.services.yml logs -f ollama
```

### Log Levels
```bash
# Set in environment
LOG_LEVEL=DEBUG docker-compose -f docker-compose.services.yml up -d
```

## Stopping Services

### Stop All Services
```bash
docker-compose -f docker-compose.services.yml down
```

### Stop Specific Service
```bash
docker-compose -f docker-compose.services.yml stop api
docker-compose -f docker-compose.services.yml stop docling
```

### Clean Everything
```bash
docker-compose -f docker-compose.services.yml down -v
# Removes containers, networks, volumes
```

## Troubleshooting

### Check Service Status
```bash
docker-compose -f docker-compose.services.yml ps
```

### Verify Network Connectivity
```bash
# From API service to Ollama
docker exec docling-api-server curl http://ollama:11434/api/tags

# From Docling to Ollama
docker exec docling-converter curl http://ollama:11434/api/tags
```

### Test API Endpoints
```bash
# Health check
curl http://localhost:5000/health

# Configuration
curl http://localhost:5000/config

# Status
curl http://localhost:5000/status
```

### View Container Resource Usage
```bash
docker stats docling-api-server docling-converter docling-graph-ingest ollama-server
```

## Performance Baseline

**Single 16-page PDF:**
- Docling conversion: ~200 seconds (VLM-bound)
- Graph ingestion: ~2 seconds (data extraction)
- API response: <1 second (orchestration)
- **Total**: ~202 seconds

**Throughput**: ~1 document per 3-4 minutes (single instance)

## Future Enhancements

1. **Job Queue**: Redis/RabbitMQ for async processing
2. **Metrics**: Prometheus monitoring, Grafana dashboards
3. **Caching**: LRU cache for repeated documents
4. **GPU**: NVIDIA container runtime for speedup
5. **API Gateway**: Kong/Traefik for load balancing
6. **Database**: Store results in PostgreSQL/MongoDB
7. **Notifications**: Webhook callbacks on completion

## Quick Reference

```bash
# Start
docker-compose -f docker-compose.services.yml up -d

# Process PDF
curl -X POST http://localhost:5000/pipeline

# Check status
curl http://localhost:5000/status

# View outputs
ls -la output/

# Stop
docker-compose -f docker-compose.services.yml down
```
