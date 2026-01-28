"""
Docker-based graph ingestion service for GraphRAG

This module provides the entry point for the graph ingestion Docker service.
It continuously monitors the output folder for new documents and ingests them
into the PostgreSQL vector database.

Environment Variables:
    DB_HOST: PostgreSQL host (default: postgres)
    DB_PORT: PostgreSQL port (default: 5432)
    DB_USER: PostgreSQL user (default: docling)
    DB_PASSWORD: PostgreSQL password (default: docling_secure_pass)
    DB_NAME: PostgreSQL database (default: docling_graph)
    OUTPUT_FOLDER: Output folder containing XML files (default: /app/output)
    WATCH_MODE: Enable watching for new files (default: false)
    WATCH_INTERVAL: Check interval in seconds (default: 30)
"""

import argparse
import logging
import os
import sys
import time
from pathlib import Path

from graph_ingest import GraphDatabase, DocumentGraphExtractor

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def ingest_single_run(output_folder: str, reset: bool = False) -> int:
    """Run a single ingestion pass."""
    output_path = Path(output_folder)
    xml_files = list(output_path.glob("*.xml"))

    if not xml_files:
        logger.info(f"No XML files found in {output_folder}")
        return 0

    logger.info(f"Found {len(xml_files)} XML files to process")
    
    db = GraphDatabase()
    processed = 0
    
    try:
        db.connect()
        
        if reset:
            logger.info("Initializing database schema...")
            db.initialize_schema()
        
        for xml_file in xml_files:
            try:
                logger.info(f"Processing: {xml_file.name}")
                extractor = DocumentGraphExtractor(db)
                node_count, edge_count = extractor.extract_from_xml(str(xml_file))
                
                db.update_document_metadata(
                    doc_name=xml_file.stem,
                    node_count=node_count,
                    edge_count=edge_count
                )
                
                logger.info(f"✓ {xml_file.name}: {node_count} nodes, {edge_count} edges")
                processed += 1
                
            except Exception as e:
                logger.error(f"✗ Error processing {xml_file.name}: {e}")
                continue
    
    finally:
        db.close()
    
    return processed


def watch_and_ingest(output_folder: str, interval: int = 30):
    """Watch folder for new files and ingest continuously."""
    output_path = Path(output_folder)
    output_path.mkdir(parents=True, exist_ok=True)
    
    processed_files = set()
    logger.info(f"Watching {output_folder} for new files (interval: {interval}s)")
    
    try:
        while True:
            xml_files = set(output_path.glob("*.xml"))
            new_files = xml_files - processed_files
            
            if new_files:
                logger.info(f"Found {len(new_files)} new file(s)")
                db = GraphDatabase()
                
                try:
                    db.connect()
                    
                    for xml_file in new_files:
                        try:
                            logger.info(f"Ingesting: {xml_file.name}")
                            extractor = DocumentGraphExtractor(db)
                            node_count, edge_count = extractor.extract_from_xml(str(xml_file))
                            
                            db.update_document_metadata(
                                doc_name=xml_file.stem,
                                node_count=node_count,
                                edge_count=edge_count
                            )
                            
                            logger.info(f"✓ {xml_file.name}: {node_count} nodes, {edge_count} edges")
                            processed_files.add(xml_file)
                            
                        except Exception as e:
                            logger.error(f"✗ Error ingesting {xml_file.name}: {e}")
                
                finally:
                    db.close()
            
            logger.debug(f"Waiting {interval}s before next check...")
            time.sleep(interval)
    
    except KeyboardInterrupt:
        logger.info("\nWatch mode stopped by user")


def main():
    """Main entry point for graph ingestion service."""
    parser = argparse.ArgumentParser(
        description="GraphRAG document graph ingestion service"
    )
    parser.add_argument(
        "--output-folder",
        default=os.getenv("OUTPUT_FOLDER", "/app/output"),
        help="Path to output folder (default: /app/output)"
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset database schema"
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        default=os.getenv("WATCH_MODE", "false").lower() == "true",
        help="Enable watch mode for continuous monitoring"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=int(os.getenv("WATCH_INTERVAL", "30")),
        help="Watch interval in seconds (default: 30)"
    )
    
    args = parser.parse_args()
    
    try:
        if args.watch:
            watch_and_ingest(args.output_folder, args.interval)
        else:
            count = ingest_single_run(args.output_folder, args.reset)
            logger.info(f"Ingestion complete: {count} files processed")
            return 0 if count > 0 else 1
    
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
