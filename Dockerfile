FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY src/requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY src/ ./src/

# Create data and output directories with proper permissions
RUN mkdir -p /app/data /app/output

# Create non-root user
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app

USER appuser

# Set environment variables
ENV OLLAMA_HOST=${OLLAMA_HOST:-http://host.docker.internal:11434}
ENV PYTHONUNBUFFERED=1
ENV LOG_LEVEL=INFO

# Volume mount points
VOLUME ["/data", "/output"]

# Run the conversion pipeline
ENTRYPOINT ["python", "-m", "src.docling"]
