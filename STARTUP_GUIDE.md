# Service Startup Guide

## 🚀 Launch Full Stack (All Services)

```bash
cd d:\graphragdemo

# Start all services (Ollama + Docling + Graph + API)
docker-compose -f docker-compose.services.yml up -d

# Wait for Ollama to be ready
sleep 10

# Pull the granite-docling model
docker exec ollama-server ollama pull ibm/granite-docling:latest

# Verify services are running
docker-compose -f docker-compose.services.yml ps
```

**What's running:**
- Ollama (LLM inference) - Port 11434
- Docling (PDF→XML converter)
- Docling Graph (XML→Knowledge Graph)
- API Server - Port 5000

## 📝 Process a Document

### Option 1: Via REST API (Recommended)

```bash
# Copy PDF to data folder
copy "C:\path\to\document.pdf" .\data\

# Start pipeline
curl -X POST http://localhost:5000/pipeline

# Check status
curl http://localhost:5000/status

# List outputs
curl http://localhost:5000/output
```

### Option 2: Via Docker Commands

```bash
# Copy PDF
copy "C:\path\to\document.pdf" .\data\

# Run conversion only
docker-compose -f docker-compose.services.yml run --rm docling

# Run graph ingestion only
docker-compose -f docker-compose.services.yml run --rm docling-graph
```

### Option 3: Sequential Batch

```bash
# Run conversion service
docker-compose -f docker-compose.services.yml run --rm docling

# Wait for completion...

# Run graph service
docker-compose -f docker-compose.services.yml run --rm docling-graph
```

## 🔍 Monitor Services

### Check All Services
```bash
docker-compose -f docker-compose.services.yml ps
```

**Expected Output:**
```
NAME                    STATUS      PORTS
ollama-server          Up          0.0.0.0:11434->11434/tcp
docling-converter      Exit 0
docling-graph-ingest   Exit 0
docling-api-server     Up          0.0.0.0:5000->5000/tcp
```

### View Logs

```bash
# All logs
docker-compose -f docker-compose.services.yml logs -f

# Specific service
docker-compose -f docker-compose.services.yml logs -f api
docker-compose -f docker-compose.services.yml logs -f docling
docker-compose -f docker-compose.services.yml logs -f docling-graph
docker-compose -f docker-compose.services.yml logs -f ollama
```

### Check Resource Usage
```bash
docker stats \
  docling-api-server \
  docling-converter \
  docling-graph-ingest \
  ollama-server
```

## 🌐 API Access

### Endpoints

```bash
# Health check
curl http://localhost:5000/health

# API documentation
# Open in browser: http://localhost:5000/docs

# Configuration
curl http://localhost:5000/config

# Status
curl http://localhost:5000/status

# List outputs
curl http://localhost:5000/output

# Start conversion
curl -X POST http://localhost:5000/convert

# Start graph ingestion
curl -X POST http://localhost:5000/ingest

# Start full pipeline (background)
curl -X POST http://localhost:5000/pipeline
```

### Interactive Documentation

Open in browser:
- Swagger UI: http://localhost:5000/docs
- ReDoc: http://localhost:5000/redoc

## 📁 Output Files

After processing, check `./output/`:

```bash
# List all outputs
dir output\

# View XML
type output\document_name.xml | more

# View JSON graph
type output\document_name_graph.json | jq .

# Open HTML visualization
start output\document_name_graph.html
```

## ✅ Verification Checklist

- [ ] All 4 services started: `docker ps`
- [ ] Ollama health: `curl http://localhost:11434/api/tags`
- [ ] API responding: `curl http://localhost:5000/health`
- [ ] Model present: `ollama list` in Ollama
- [ ] Data folder: `./data/` contains PDF
- [ ] Output folder: `./output/` is writable

## 🐛 Troubleshooting

### Services Won't Start
```bash
# Check if ports are in use
netstat -ano | findstr 5000
netstat -ano | findstr 11434

# Kill process using port
taskkill /PID <PID> /F

# Restart
docker-compose -f docker-compose.services.yml up -d
```

### Ollama Model Not Found
```bash
# List available models
docker exec ollama-server ollama list

# Pull model if missing
docker exec ollama-server ollama pull ibm/granite-docling:latest
```

### API Not Responding
```bash
# Check if running
docker ps | findstr docling-api

# View logs
docker-compose -f docker-compose.services.yml logs api

# Restart API
docker-compose -f docker-compose.services.yml restart api
```

### Conversion/Graph Services Exited
```bash
# Check exit code (0 = success)
docker-compose -f docker-compose.services.yml ps

# View logs for errors
docker-compose -f docker-compose.services.yml logs docling
docker-compose -f docker-compose.services.yml logs docling-graph

# Re-run
docker-compose -f docker-compose.services.yml run --rm docling
```

### Out of Memory
```bash
# Increase Docker Desktop memory
# Docker Desktop Settings → Resources → Memory → Set to 8GB+

# Or process one document at a time
```

## 🔗 Integration Examples

### Python Client
```python
import requests
import time

api = "http://localhost:5000"

# Start pipeline
print("Starting pipeline...")
requests.post(f"{api}/pipeline")

# Wait for completion
time.sleep(30)

# Get results
status = requests.get(f"{api}/status").json()
print(status)

# List outputs
outputs = requests.get(f"{api}/output").json()
print(f"Generated files: {outputs}")
```

### PowerShell Workflow
```powershell
# Copy document
Copy-Item "C:\Documents\research.pdf" -Destination ".\data\"

# Start pipeline
$response = Invoke-WebRequest -Uri "http://localhost:5000/pipeline" -Method POST
$response.Content | ConvertFrom-Json

# Wait and check status
Start-Sleep -Seconds 30
$status = Invoke-WebRequest -Uri "http://localhost:5000/status" | ConvertFrom-Json
$status

# Open results
Start-Process .\output\research_graph.html
```

### Bash Workflow
```bash
#!/bin/bash

# Copy document
cp ~/Downloads/paper.pdf ./data/

# Start pipeline
echo "Processing document..."
curl -X POST http://localhost:5000/pipeline

# Wait for completion
sleep 30

# Get status
echo "Status:"
curl http://localhost:5000/status | jq .

# List outputs
echo "Generated files:"
curl http://localhost:5000/output | jq .

# Open visualization
echo "Opening visualization..."
open ./output/paper_graph.html
```

## 📊 Performance Notes

| Step | Time | Hardware |
|------|------|----------|
| PDF→XML | 200-250s | i7 CPU |
| XML→Graph | 2-3s | All platforms |
| JSON export | <1s | All platforms |
| HTML export | <1s | All platforms |

**Typical flow**: 16-page PDF in ~3.5 minutes (1 minute if you skip VLM)

## 🛑 Stopping Services

### Stop All (Keep Data)
```bash
docker-compose -f docker-compose.services.yml stop
```

### Stop and Remove (Keep Data)
```bash
docker-compose -f docker-compose.services.yml down
```

### Full Cleanup (Delete Everything)
```bash
docker-compose -f docker-compose.services.yml down -v
```

This removes:
- Containers
- Networks
- Volumes (including Ollama model cache!)

## 📚 Full Documentation

For detailed information, see:
- `DOCLING_GRAPH_GUIDE.md` - Complete feature guide
- `SERVICES_ARCHITECTURE.md` - Technical architecture
- `docker/README.md` - Docker-specific documentation
- API Docs: http://localhost:5000/docs (live documentation)

## 🎯 Common Tasks

### Process Multiple Documents
```bash
# Copy multiple PDFs
copy *.pdf .\data\

# Run pipeline (processes all)
curl -X POST http://localhost:5000/pipeline

# Check which completed
curl http://localhost:5000/output | jq .json_files
```

### Export to Neo4j
```bash
# Generate Cypher files
docker-compose -f docker-compose.services.yml run \
  -e GRAPH_OUTPUT_FORMAT=cypher \
  --rm docling-graph

# Import to Neo4j
neo4j-shell -u neo4j -p password < output/document_graph.cypher
```

### Get Quick Statistics
```bash
# Count processed documents
dir output\*.xml | measure-object -property Length

# Check graph sizes
type output\*_graph.json | jq '.nodes | length'
```

## ✨ Quick Reference

```bash
# Start everything
docker-compose -f docker-compose.services.yml up -d
docker exec ollama-server ollama pull ibm/granite-docling:latest

# Add PDF
copy "path/to/document.pdf" .\data\

# Process
curl -X POST http://localhost:5000/pipeline

# Check status
curl http://localhost:5000/status | jq .

# View results
dir output\

# Visualize
start output\document_graph.html

# Stop
docker-compose -f docker-compose.services.yml down
```

---

**Need Help?**
- Check logs: `docker-compose -f docker-compose.services.yml logs -f`
- API docs: http://localhost:5000/docs
- GitHub: https://github.com/IBM/docling-graph
