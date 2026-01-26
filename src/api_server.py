"""
REST API service for Docling and Docling Graph integration.

This service provides HTTP endpoints for document conversion and graph ingestion.
It orchestrates between Docling (PDF→XML) and Docling Graph (XML→Knowledge Graph).

Usage:
    python -m src.api_server
    
Environment Variables:
    API_HOST: API host (default: 0.0.0.0)
    API_PORT: API port (default: 5000)
    DOCLING_DATA_FOLDER: Path to data folder (default: /app/data)
    DOCLING_OUTPUT_FOLDER: Path to output folder (default: /app/output)
"""

import json
import logging
import os
from pathlib import Path
from typing import Dict, Any

try:
    from fastapi import FastAPI, HTTPException, BackgroundTasks
    from fastapi.responses import JSONResponse
    import uvicorn
except ImportError:
    raise ImportError(
        "FastAPI is required for API service. "
        "Install with: pip install fastapi uvicorn[standard]"
    )

from src.docling import process_data_folder
from src.docling_graph_ingest import process_docling_folder

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Docling & Docling Graph API",
    description="API for document conversion and knowledge graph extraction",
    version="1.0.0"
)

# Configuration
DATA_FOLDER = Path(os.environ.get("DOCLING_DATA_FOLDER", "/app/data"))
OUTPUT_FOLDER = Path(os.environ.get("DOCLING_OUTPUT_FOLDER", "/app/output"))


@app.get("/health")
async def health_check() -> Dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy", "service": "docling-api"}


@app.get("/config")
async def get_config() -> Dict[str, Any]:
    """Get current configuration."""
    return {
        "data_folder": str(DATA_FOLDER),
        "output_folder": str(OUTPUT_FOLDER),
        "features": ["docling_conversion", "graph_ingestion"]
    }


@app.post("/convert")
async def convert_pdfs() -> Dict[str, Any]:
    """
    Convert all PDFs in data folder to Docling format.
    
    Returns:
        Conversion results with file status
    """
    logger.info("POST /convert - Starting PDF conversion")
    
    try:
        results = process_data_folder(DATA_FOLDER, OUTPUT_FOLDER)
        return {
            "status": "success",
            "operation": "pdf_conversion",
            "results": results
        }
    except Exception as e:
        logger.error(f"Conversion error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ingest")
async def ingest_graphs() -> Dict[str, Any]:
    """
    Ingest Docling XML files and generate knowledge graphs.
    
    Returns:
        Graph ingestion results
    """
    logger.info("POST /ingest - Starting graph ingestion")
    
    try:
        results = process_docling_folder(DATA_FOLDER, OUTPUT_FOLDER)
        return {
            "status": "success",
            "operation": "graph_ingestion",
            "results": results
        }
    except Exception as e:
        logger.error(f"Ingestion error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/pipeline")
async def run_full_pipeline(background_tasks: BackgroundTasks) -> Dict[str, Any]:
    """
    Run full pipeline: PDF conversion → Graph ingestion.
    
    This runs asynchronously in the background.
    
    Returns:
        Status and results
    """
    logger.info("POST /pipeline - Starting full pipeline")
    
    def execute_pipeline():
        """Execute the full pipeline in background."""
        try:
            logger.info("Pipeline step 1: PDF conversion")
            conversion_results = process_data_folder(DATA_FOLDER, OUTPUT_FOLDER)
            
            logger.info("Pipeline step 2: Graph ingestion")
            ingestion_results = process_docling_folder(DATA_FOLDER, OUTPUT_FOLDER)
            
            # Save pipeline results
            summary = {
                "status": "completed",
                "conversion": conversion_results,
                "ingestion": ingestion_results,
                "timestamp": None  # Filled by datetime in actual results
            }
            
            summary_path = OUTPUT_FOLDER / "pipeline_summary.json"
            with open(summary_path, 'w') as f:
                json.dump(summary, f, indent=2)
            
            logger.info("Pipeline execution completed successfully")
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
    
    background_tasks.add_task(execute_pipeline)
    
    return {
        "status": "initiated",
        "operation": "full_pipeline",
        "message": "Pipeline running in background. Check /output folder for results."
    }


@app.get("/status")
async def get_status() -> Dict[str, Any]:
    """Get processing status and recent results."""
    try:
        # Check for summary files
        conversion_summary = OUTPUT_FOLDER / "conversion_summary.json"
        ingestion_summary = OUTPUT_FOLDER / "graph_ingestion_summary.json"
        pipeline_summary = OUTPUT_FOLDER / "pipeline_summary.json"
        
        status = {
            "output_folder": str(OUTPUT_FOLDER),
            "files": {
                "conversion_summary": conversion_summary.exists(),
                "ingestion_summary": ingestion_summary.exists(),
                "pipeline_summary": pipeline_summary.exists()
            }
        }
        
        # Load latest results if available
        if conversion_summary.exists():
            with open(conversion_summary) as f:
                status["latest_conversion"] = json.load(f)
        
        if ingestion_summary.exists():
            with open(ingestion_summary) as f:
                status["latest_ingestion"] = json.load(f)
        
        return status
    except Exception as e:
        logger.error(f"Status check error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/output")
async def list_outputs() -> Dict[str, Any]:
    """List all output files."""
    try:
        outputs = {
            "xml_files": [f.name for f in OUTPUT_FOLDER.glob("*.xml")],
            "json_files": [f.name for f in OUTPUT_FOLDER.glob("*.json")],
            "graph_files": [f.name for f in OUTPUT_FOLDER.glob("*graph*")],
            "html_files": [f.name for f in OUTPUT_FOLDER.glob("*.html")]
        }
        return outputs
    except Exception as e:
        logger.error(f"Output listing error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/docs")
async def api_docs() -> Dict[str, str]:
    """API documentation."""
    return {
        "title": "Docling & Docling Graph API",
        "endpoints": {
            "GET /health": "Health check",
            "GET /config": "Current configuration",
            "GET /status": "Processing status",
            "GET /output": "List output files",
            "POST /convert": "Convert PDFs to Docling format",
            "POST /ingest": "Ingest XML to knowledge graphs",
            "POST /pipeline": "Run full pipeline (convert + ingest)"
        },
        "api_docs": "http://localhost:5000/docs (Swagger UI)",
        "redoc": "http://localhost:5000/redoc (ReDoc)"
    }


def main():
    """Start the API server."""
    host = os.environ.get("API_HOST", "0.0.0.0")
    port = int(os.environ.get("API_PORT", "5000"))
    
    logger.info(f"Starting API server on {host}:{port}")
    
    uvicorn.run(
        "src.api_server:app",
        host=host,
        port=port,
        reload=False,
        log_level="info"
    )


if __name__ == "__main__":
    main()
