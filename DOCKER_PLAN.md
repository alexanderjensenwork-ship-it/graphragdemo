# Docker Implementation Plan

## Goal
Containerize the Docling + Ollama pipeline using Docker Desktop and docker-compose to enable:
- Independent scaling of services
- Easy deployment and reproducibility
- Connection to external Ollama instance
- Volume mounts for data/output persistence

## Architecture

```
Docker Compose Setup:
┌─────────────────────────────────────────────────────────────────┐
│                      Docker Compose Network                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌──────────────────────────┐         ┌──────────────────────┐   │
│  │  Docling Service         │         │  Ollama Service      │   │
│  │  (Python + Docling)      │────────→│  (External or Local) │   │
│  │                          │  API    │  :11434              │   │
│  │  - Processes PDFs        │         │                      │   │
│  │  - Calls Ollama on       │         └──────────────────────┘   │
│  │    http://ollama:11434   │                                    │
│  │  - Outputs XML + JSON    │                                    │
│  └──────────────────────────┘                                    │
│          ↑           ↓                                             │
│     /data        /output                                          │
│   (mount)       (mount)                                           │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
```

## Stage 1: Create Dockerfile

**Goal**: Build a Docker image with Python, Docling, and required dependencies

**File**: `Dockerfile`

**Contents**:
- Base image: `python:3.11-slim`
- Install dependencies from `requirements.txt`
- Copy source code
- Expose optional port for health checks
- Set entrypoint to run `src/docling.py`

**Key Features**:
- Non-root user for security
- Multi-stage build (optional for optimization)
- Volume mount points: `/data` (input) and `/output` (output)
- Environment variables for Ollama URL configuration

## Stage 2: Create docker-compose.yml

**Goal**: Orchestrate Docling and Ollama services with networking

**Configuration**:
- **docling service**:
  - Build from local Dockerfile
  - Volumes: `/data` and `/output`
  - Environment: `OLLAMA_HOST=http://ollama:11434`
  - Depends on: `ollama` service
  - Restart policy: `no` (runs once)

- **ollama service** (options):
  - **Option A**: External Ollama
    - Don't define in compose, use `external_links`
    - Point to `OLLAMA_HOST=http://host.docker.internal:11434` on Windows
  - **Option B**: Internal Ollama container
    - Pull ollama image: `ollama/ollama:latest`
    - Volume: `/home/ollama/.ollama` for model persistence
    - Port: `11434:11434` exposed
    - GPU support via device configuration

## Stage 3: Environment Configuration

**File**: `.env` (optional)

```
OLLAMA_HOST=http://host.docker.internal:11434
OLLAMA_MODEL=ibm/granite-docling:latest
LOG_LEVEL=INFO
```

**Stage 4: Update src/docling.py

**Changes needed**:
- Read `OLLAMA_HOST` from environment (fallback to `http://localhost:11434`)
- Read `OLLAMA_MODEL` from environment
- Read `LOG_LEVEL` from environment

## Stage 5: Update requirements.txt

**Ensure contains**:
```
docling[llm]>=1.20.0
python-dotenv>=1.0.0
requests>=2.31.0
```

## Stage 6: Build & Run

**Commands**:
```bash
# Build the Docling image
docker-compose build

# Run with external Ollama (on host machine)
docker-compose up

# Run with internal Ollama
docker-compose -f docker-compose.yml -f docker-compose.ollama.yml up

# View logs
docker-compose logs -f docling

# Stop services
docker-compose down
```

## Implementation Steps

1. Create `Dockerfile` in project root
2. Create `docker-compose.yml` for external Ollama
3. Create `docker-compose.ollama.yml` (optional) for bundled Ollama
4. Create `.dockerignore` for cleaner builds
5. Update `src/docling.py` to read environment variables
6. Test with external Ollama on Windows host
7. Test with bundled Ollama (if GPU available)
8. Create `docker/README.md` with usage instructions

## File Structure

```
d:\graphragdemo\
├── Dockerfile
├── docker-compose.yml
├── docker-compose.ollama.yml (optional)
├── .dockerignore
├── docker/
│   └── README.md (usage guide)
├── src/
│   ├── docling.py
│   └── requirements.txt
├── data/
│   └── (input PDFs)
└── output/
    └── (generated XML/JSON)
```

## Windows-Specific Configuration

**For accessing host Ollama from Docker**:
- Use `host.docker.internal:11434` instead of `localhost:11434`
- Docker Desktop automatically resolves this on Windows

**Example environment variable**:
```
OLLAMA_HOST=http://host.docker.internal:11434
```

## Benefits

✅ Reproducible environment across machines
✅ Easy to share and deploy
✅ Scales to multiple PDF inputs
✅ Separate concerns (app vs. model server)
✅ No local Python installation needed
✅ Works with both local and remote Ollama

## Status: Ready for Implementation

Next steps:
1. Implement Stage 1: Dockerfile
2. Implement Stage 2: docker-compose.yml files
3. Test with external Ollama on Windows
4. Create documentation
