# Quick Start Checklist

## Before Running Docker

- [ ] Ollama running on Windows host (`ollama list` to verify)
- [ ] Input PDFs in `./data/` folder
- [ ] Output folder exists: `mkdir output`

## Running Conversion

### Option 1: External Ollama (Recommended for Windows)
```bash
# Ensure Ollama is running on host, then:
docker-compose up

# Results appear in ./output/
```

### Option 2: Bundled Ollama (Offline, Self-Contained)
```bash
# First time: slower (downloads Ollama image and model)
# But works without host Ollama dependency
docker-compose -f docker-compose.yml -f docker-compose.ollama.yml up
```

## Common Issues & Solutions

| Issue | Check |
|-------|-------|
| "Connection refused" | `ollama list` - is Ollama running? |
| "Model not found" | `ollama pull ibm/granite-docling:latest` on host |
| "Permission denied" output | `chmod 777 ./output` |
| Very slow processing | Check host CPU usage, may need to reduce Docker memory allocation |

## Verify Installation

```bash
# Test Docker build
docker-compose build

# Check image created
docker images | grep docling

# List running containers
docker ps
```

## File Locations in Container

| Path | Purpose |
|------|---------|
| `/data/` | Input PDFs (read-only) |
| `/output/` | Results - DOCTAGS XML + JSON summary |
| `/app/src/` | Application code |

## Processing Examples

### Single PDF
```bash
cp your-document.pdf ./data/
docker-compose up
# Check output folder
```

### Multiple PDFs
```bash
cp document1.pdf document2.pdf document3.pdf ./data/
docker-compose up
# All results in output folder with separate files
```

### Bundled Ollama First Run
```bash
# Takes 5-10 minutes
docker-compose -f docker-compose.yml -f docker-compose.ollama.yml up

# Model downloads to Ollama container
# Subsequent runs are fast
```

## Clean Up

```bash
# Stop containers
docker-compose down

# Remove image
docker image rm graphragdemo-docling:latest

# Remove stopped containers
docker container prune

# Deep clean (removes everything)
docker system prune -a
```

## Next Steps

1. Place PDFs in `./data/`
2. Run: `docker-compose up`
3. Check `./output/` for results
4. View logs if issues: `docker-compose logs docling`

**Time Estimate**: ~4-5 minutes per 16-page PDF with VLM processing
