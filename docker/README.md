# Docker Usage Guide

## Prerequisites

- Docker Desktop installed and running
- Ollama running locally (on Windows host machine)
- At least 4GB available RAM for container
- Input PDFs in `./data/` folder

## Quick Start (External Ollama)

### 1. Ensure Ollama is Running

On Windows host:
```powershell
ollama list
# Should show: ibm/granite-docling:latest
```

If model not installed:
```powershell
ollama pull ibm/granite-docling:latest
```

### 2. Build Docker Image

```bash
cd d:\graphragdemo
docker-compose build
```

This creates an image named `graphragdemo-docling:latest`

### 3. Run Conversion

```bash
docker-compose up
```

This will:
- Start the docling container
- Process all PDFs from `./data/`
- Save results to `./output/`
- Exit automatically when done

### 4. View Results

```bash
cat output/conversion_summary.json
cat output/2203.01017v2.xml
```

## Advanced Usage

### With Bundled Ollama Container

For complete isolation (Ollama runs in Docker too):

```bash
# Build and start both services
docker-compose -f docker-compose.yml -f docker-compose.ollama.yml up

# First run will download Ollama image (~5-10 min)
# Model will be pulled automatically if needed
```

### Custom Ollama Host

Override the Ollama endpoint:

```bash
# Use external Ollama on different port
docker-compose run -e OLLAMA_HOST=http://host.docker.internal:11435 docling

# Or modify .env file:
# OLLAMA_HOST=http://host.docker.internal:11434
docker-compose up
```

### View Logs

```bash
# Real-time logs
docker-compose logs -f docling

# Ollama service logs (if bundled)
docker-compose -f docker-compose.ollama.yml logs -f ollama
```

### Interactive Mode

```bash
# Run and keep container alive for debugging
docker-compose run -it docling /bin/bash
```

### Process Multiple PDFs

```bash
# Add PDFs to ./data/ folder
cp document1.pdf document2.pdf ./data/

# Run conversion
docker-compose up

# Results in ./output/ for each file
```

## Networking

### Windows Host Machine

When running Docker Desktop on Windows with Ollama on the host:

- Docker containers access host via: `host.docker.internal`
- Default Ollama port: `11434`
- Full URL: `http://host.docker.internal:11434`

This is already configured in `docker-compose.yml`

### Between Containers (Bundled Ollama)

When using `docker-compose.ollama.yml`:

- Services communicate via service names
- Docling connects to: `http://ollama:11434`
- Docker's built-in DNS resolves service names

## Troubleshooting

### "Connection refused" Error

**Problem**: `requests.exceptions.ConnectionError`

**Solutions**:
1. Verify Ollama is running on host:
   ```bash
   ollama list
   ```

2. Check network connectivity:
   ```bash
   docker-compose exec docling ping host.docker.internal
   ```

3. Verify port 11434:
   ```bash
   netstat -ano | findstr 11434
   ```

### Model Not Found

**Problem**: `Model 'ibm/granite-docling:latest' not found`

**Solution**:
```bash
# On host machine
ollama pull ibm/granite-docling:latest

# Verify
ollama list | findstr granite-docling
```

### Out of Memory

**Problem**: Container crashes or very slow processing

**Solutions**:
1. Increase Docker Desktop memory:
   - Docker Desktop Settings → Resources → Memory → increase to 8GB

2. Process PDFs individually:
   ```bash
   cp data/file1.pdf data/temp.pdf
   docker-compose up
   rm data/temp.pdf
   ```

### Permission Denied on Output

**Problem**: Cannot write to `./output/`

**Solution**:
```bash
# Fix output directory permissions
chmod 777 ./output

# Or recreate with proper permissions
rm -rf output
mkdir -p output
chmod 777 output
```

## Performance Tips

1. **Use bundled Ollama**: Reduces network latency
2. **SSD storage**: Much faster PDF processing
3. **Dedicated GPU**: Enable CUDA in docker-compose.ollama.yml
4. **Single large PDF**: Faster than many small ones

## Cleanup

```bash
# Stop containers
docker-compose down

# Remove image
docker-compose down --rmi local

# Clean everything (including volumes)
docker-compose down -v

# Prune unused Docker resources
docker system prune -a
```

## File Structure

```
d:\graphragdemo\
├── Dockerfile              # Container build definition
├── docker-compose.yml      # Compose config (external Ollama)
├── docker-compose.ollama.yml # Compose config (bundled Ollama)
├── .dockerignore           # Files excluded from build
├── docker/
│   └── README.md (this file)
├── data/
│   └── *.pdf (input files)
├── output/
│   ├── *.xml (doctags format)
│   ├── *.md (markdown)
│   └── conversion_summary.json
└── src/
    ├── docling.py
    └── requirements.txt
```

## Next Steps

1. Ensure Ollama running: `ollama list`
2. Build image: `docker-compose build`
3. Add PDFs to `./data/`
4. Run: `docker-compose up`
5. Check results in `./output/`

## Useful Docker Commands

```bash
# List running containers
docker ps

# List all containers
docker ps -a

# View container stats
docker stats

# Execute command in container
docker-compose exec docling ls -la /output

# Remove stopped containers
docker container prune

# View image history
docker image history graphragdemo-docling
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_HOST` | `http://host.docker.internal:11434` | Ollama API endpoint |
| `PYTHONUNBUFFERED` | `1` | Real-time Python logging |
| `LOG_LEVEL` | `INFO` | Logging verbosity |

## Support

For issues or questions:
1. Check Docker Desktop logs
2. Review container logs: `docker-compose logs docling`
3. Verify Ollama: `ollama list`
4. Test connection: `docker-compose exec docling curl http://host.docker.internal:11434/api/tags`
