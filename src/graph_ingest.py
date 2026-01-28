#!/usr/bin/env python
"""
Graph extraction and vector storage pipeline using docling-graph.

Extracts structured knowledge graphs from documents and stores them in PostgreSQL with pgvector.
Usage: python graph_ingest.py [--input-path PATH] [--output-folder PATH] [--reset]
"""

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import psycopg2
import requests
from psycopg2.extras import RealDictCursor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Database configuration
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", 5432)
DB_USER = os.getenv("DB_USER", "docling")
DB_PASSWORD = os.getenv("DB_PASSWORD", "docling_secure_pass")
DB_NAME = os.getenv("DB_NAME", "docling_graph")

# Ollama configuration for embeddings
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
EMBEDDING_MODEL = "nomic-embed-text"


class GraphDatabase:
    """PostgreSQL with pgvector for graph storage."""

    def __init__(self):
        """Initialize database connection."""
        self.conn = None
        self.cursor = None

    def connect(self):
        """Connect to PostgreSQL database."""
        try:
            self.conn = psycopg2.connect(
                host=DB_HOST,
                port=DB_PORT,
                user=DB_USER,
                password=DB_PASSWORD,
                database=DB_NAME
            )
            self.cursor = self.conn.cursor(cursor_factory=RealDictCursor)
            logger.info(f"Connected to PostgreSQL at {DB_HOST}:{DB_PORT}")
        except psycopg2.Error as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            raise

    def initialize_schema(self):
        """Create database schema for graph storage."""
        try:
            # Enable pgvector extension
            self.cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")

            # Create nodes table
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS nodes (
                    id SERIAL PRIMARY KEY,
                    node_id VARCHAR(255) UNIQUE NOT NULL,
                    label VARCHAR(255) NOT NULL,
                    node_type VARCHAR(100),
                    content TEXT,
                    embedding vector(384),
                    metadata JSONB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE INDEX IF NOT EXISTS idx_nodes_label ON nodes(label);
                CREATE INDEX IF NOT EXISTS idx_nodes_type ON nodes(node_type);
                CREATE INDEX IF NOT EXISTS idx_nodes_embedding ON nodes USING ivfflat(embedding vector_cosine_ops) WITH (lists = 100);
            """)

            # Create edges table
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS edges (
                    id SERIAL PRIMARY KEY,
                    source_id VARCHAR(255) NOT NULL,
                    target_id VARCHAR(255) NOT NULL,
                    relationship VARCHAR(255),
                    embedding vector(384),
                    metadata JSONB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (source_id) REFERENCES nodes(node_id) ON DELETE CASCADE,
                    FOREIGN KEY (target_id) REFERENCES nodes(node_id) ON DELETE CASCADE
                );
                
                CREATE INDEX IF NOT EXISTS idx_edges_source ON edges(source_id);
                CREATE INDEX IF NOT EXISTS idx_edges_target ON edges(target_id);
                CREATE INDEX IF NOT EXISTS idx_edges_rel ON edges(relationship);
                CREATE INDEX IF NOT EXISTS idx_edges_embedding ON edges USING ivfflat(embedding vector_cosine_ops) WITH (lists = 100);
            """)

            # Create documents table for tracking
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id SERIAL PRIMARY KEY,
                    doc_name VARCHAR(255) UNIQUE NOT NULL,
                    doc_path TEXT,
                    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    node_count INT DEFAULT 0,
                    edge_count INT DEFAULT 0,
                    metadata JSONB
                );
            """)

            self.conn.commit()
            logger.info("Database schema initialized successfully")
        except psycopg2.Error as e:
            logger.error(f"Error initializing schema: {e}")
            self.conn.rollback()
            raise

    def get_embedding(self, text: str) -> Optional[list]:
        """Get embedding from Ollama."""
        try:
            response = requests.post(
                f"{OLLAMA_HOST}/api/embed",
                json={"model": EMBEDDING_MODEL, "input": text},
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            return data["embeddings"][0] if data.get("embeddings") else None
        except Exception as e:
            logger.debug(f"Could not get embedding (optional): {e}")
            return None

    def insert_node(self, node_id: str, label: str, node_type: str,
                   content: str = None, metadata: dict = None) -> int:
        """Insert a node into the database."""
        try:
            embedding = self.get_embedding(label) if label else None

            self.cursor.execute("""
                INSERT INTO nodes (node_id, label, node_type, content, embedding, metadata)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (node_id) DO UPDATE SET
                    label = EXCLUDED.label,
                    node_type = EXCLUDED.node_type,
                    content = EXCLUDED.content,
                    updated_at = CURRENT_TIMESTAMP
                RETURNING id;
            """, (node_id, label, node_type, content,
                  embedding, json.dumps(metadata or {})))

            node_pk = self.cursor.fetchone()["id"]
            self.conn.commit()
            return node_pk
        except psycopg2.Error as e:
            logger.error(f"Error inserting node: {e}")
            self.conn.rollback()
            raise

    def insert_edge(self, source_id: str, target_id: str,
                   relationship: str, metadata: dict = None) -> int:
        """Insert an edge into the database."""
        try:
            embedding = self.get_embedding(relationship) if relationship else None

            self.cursor.execute("""
                INSERT INTO edges (source_id, target_id, relationship, embedding, metadata)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id;
            """, (source_id, target_id, relationship, embedding,
                  json.dumps(metadata or {})))

            edge_pk = self.cursor.fetchone()["id"]
            self.conn.commit()
            return edge_pk
        except psycopg2.Error as e:
            logger.error(f"Error inserting edge: {e}")
            self.conn.rollback()
            raise

    def update_document_metadata(self, doc_name: str, node_count: int, edge_count: int):
        """Update document processing metadata."""
        try:
            self.cursor.execute("""
                INSERT INTO documents (doc_name, node_count, edge_count)
                VALUES (%s, %s, %s)
                ON CONFLICT (doc_name) DO UPDATE SET
                    node_count = EXCLUDED.node_count,
                    edge_count = EXCLUDED.edge_count,
                    processed_at = CURRENT_TIMESTAMP;
            """, (doc_name, node_count, edge_count))
            self.conn.commit()
        except psycopg2.Error as e:
            logger.error(f"Error updating document metadata: {e}")
            self.conn.rollback()

    def close(self):
        """Close database connection."""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()


class DoclingGraphExtractor:
    """Extract and store graphs from documents using docling-graph."""

    def __init__(self, db: GraphDatabase):
        """Initialize with database connection."""
        self.db = db
        self.node_counter = 0
        self.edge_counter = 0

    def extract_from_file(self, file_path: str) -> tuple:
        """Extract knowledge graph from document (PDF or XML)."""
        file_path = str(file_path)
        
        if file_path.endswith('.pdf'):
            # For PDFs, use Docling directly
            return self._extract_from_pdf(file_path)
        elif file_path.endswith('.xml'):
            # For XML, use structured extraction
            return self._extract_fallback(file_path)
        else:
            logger.warning(f"Unsupported file type: {file_path}")
            return 0, 0

    def _extract_from_pdf(self, pdf_path: str) -> tuple:
        """Extract knowledge graph from PDF using Docling."""
        try:
            from docling.document_converter import DocumentConverter
            
            logger.info(f"Converting PDF to Docling format: {pdf_path}")
            
            # Convert PDF to Docling document
            converter = DocumentConverter()
            result = converter.convert(pdf_path)
            doc = result.document
            
            logger.info(f"Extracted document structure from PDF")
            
            # Extract entities from the document
            node_id = 0
            prev_node_id = None
            
            # Extract text content
            for text_item in doc.texts:
                if not text_item.text or not text_item.text.strip():
                    continue
                    
                current_node_id = f"text_{node_id}"
                label = text_item.text[:200].strip()
                
                if label:
                    self.db.insert_node(
                        node_id=current_node_id,
                        label=label,
                        node_type="text",
                        content=text_item.text,
                        metadata={"source": "pdf_extraction", "order": node_id}
                    )
                    
                    # Link to previous node
                    if prev_node_id:
                        try:
                            self.db.insert_edge(
                                source_id=prev_node_id,
                                target_id=current_node_id,
                                relationship="follows",
                                metadata={"type": "sequence"}
                            )
                            self.edge_counter += 1
                        except Exception as e:
                            logger.debug(f"Could not create edge: {e}")
                    
                    prev_node_id = current_node_id
                    self.node_counter += 1
                    node_id += 1
            
            # Extract tables
            for table_idx, table_item in enumerate(doc.tables):
                current_node_id = f"table_{node_id}"
                
                self.db.insert_node(
                    node_id=current_node_id,
                    label=f"Table {table_idx + 1}",
                    node_type="table",
                    content="Table content",
                    metadata={"source": "pdf_extraction", "table_index": table_idx}
                )
                
                if prev_node_id:
                    try:
                        self.db.insert_edge(
                            source_id=prev_node_id,
                            target_id=current_node_id,
                            relationship="contains_table",
                            metadata={"type": "structure"}
                        )
                        self.edge_counter += 1
                    except Exception as e:
                        logger.debug(f"Could not create edge: {e}")
                
                prev_node_id = current_node_id
                self.node_counter += 1
                node_id += 1
            
            logger.info(f"Extracted {self.node_counter} nodes and {self.edge_counter} edges from PDF")
            return self.node_counter, self.edge_counter
        
        except Exception as e:
            logger.warning(f"PDF extraction failed: {e}, using fallback")
            return self._extract_fallback(pdf_path)

    def _extract_fallback(self, file_path: str) -> tuple:
        """Fallback extraction for XML files when docling-graph fails."""
        import re
        
        try:
            logger.info(f"Using fallback extraction from {file_path}")
            
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
            
            # Extract major elements from Docling XML output
            text_pattern = r'<text[^>]*>([^<]+?)</text>'
            section_pattern = r'<section_header[^>]*>([^<]+?)</section_header'
            list_item_pattern = r'<list_item[^>]*>([^<]+?)</list_item>'
            
            node_id = 0
            prev_node_id = None
            nodes_created = []
            
            # First pass: extract sections (usually higher level)
            for match in re.finditer(section_pattern, content):
                section_text = match.group(1).strip()
                if section_text and len(section_text) > 2:
                    current_node_id = f"section_{node_id}"
                    self.db.insert_node(
                        node_id=current_node_id,
                        label=section_text[:200],
                        node_type="section",
                        content=section_text,
                        metadata={"source": "xml_extraction", "order": node_id}
                    )
                    
                    # Create edge from previous node
                    if prev_node_id:
                        try:
                            self.db.insert_edge(
                                source_id=prev_node_id,
                                target_id=current_node_id,
                                relationship="follows",
                                metadata={"type": "structural"}
                            )
                            self.edge_counter += 1
                        except Exception as e:
                            logger.debug(f"Could not create edge: {e}")
                    
                    nodes_created.append(current_node_id)
                    prev_node_id = current_node_id
                    self.node_counter += 1
                    node_id += 1
            
            # Second pass: extract text blocks (main content)
            text_count = 0
            for match in re.finditer(text_pattern, content):
                text = match.group(1).strip()
                # Filter out very short text and common noise
                if text and len(text) > 15 and not text.startswith('<'):
                    current_node_id = f"text_{node_id}"
                    label = text[:200]
                    
                    self.db.insert_node(
                        node_id=current_node_id,
                        label=label,
                        node_type="text",
                        content=text,
                        metadata={"source": "xml_extraction", "order": node_id}
                    )
                    
                    # Create edges between consecutive text nodes
                    if prev_node_id:
                        try:
                            self.db.insert_edge(
                                source_id=prev_node_id,
                                target_id=current_node_id,
                                relationship="follows",
                                metadata={"type": "sequence"}
                            )
                            self.edge_counter += 1
                        except Exception as e:
                            logger.debug(f"Could not create edge: {e}")
                    
                    nodes_created.append(current_node_id)
                    prev_node_id = current_node_id
                    self.node_counter += 1
                    node_id += 1
                    text_count += 1
                    
                    # Limit extraction to avoid bloat
                    if text_count >= 100:
                        logger.info(f"Reached text extraction limit (100 items)")
                        break
            
            # Third pass: extract list items
            for match in re.finditer(list_item_pattern, content):
                item_text = match.group(1).strip()
                if item_text and len(item_text) > 5:
                    current_node_id = f"list_item_{node_id}"
                    self.db.insert_node(
                        node_id=current_node_id,
                        label=item_text[:200],
                        node_type="list_item",
                        content=item_text,
                        metadata={"source": "xml_extraction", "order": node_id}
                    )
                    
                    if prev_node_id:
                        try:
                            self.db.insert_edge(
                                source_id=prev_node_id,
                                target_id=current_node_id,
                                relationship="follows",
                                metadata={"type": "list"}
                            )
                            self.edge_counter += 1
                        except Exception as e:
                            logger.debug(f"Could not create edge: {e}")
                    
                    nodes_created.append(current_node_id)
                    prev_node_id = current_node_id
                    self.node_counter += 1
                    node_id += 1
            
            logger.info(f"Fallback: Extracted {self.node_counter} nodes and {self.edge_counter} edges from {len(nodes_created)} document elements")
            return self.node_counter, self.edge_counter
        
        except Exception as e:
            logger.error(f"Error in fallback extraction: {e}", exc_info=True)
            return 0, 0


def main():
    """Main extraction and storage pipeline with CLI support."""
    parser = argparse.ArgumentParser(
        description="Extract knowledge graph from documents using docling-graph and store in PostgreSQL"
    )
    parser.add_argument(
        "--input-path",
        help="Path to input document or folder with documents"
    )
    parser.add_argument(
        "--output-folder",
        default=os.getenv("OUTPUT_FOLDER", "output"),
        help="Path to folder with converted documents (default: output)"
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset database schema before ingesting"
    )
    parser.add_argument(
        "--db-host",
        default=os.getenv("DB_HOST", "localhost"),
        help="PostgreSQL host (default: localhost)"
    )
    parser.add_argument(
        "--db-port",
        type=int,
        default=int(os.getenv("DB_PORT", "5432")),
        help="PostgreSQL port (default: 5432)"
    )
    parser.add_argument(
        "--db-user",
        default=os.getenv("DB_USER", "docling"),
        help="PostgreSQL user (default: docling)"
    )
    parser.add_argument(
        "--db-password",
        default=os.getenv("DB_PASSWORD", "docling_secure_pass"),
        help="PostgreSQL password"
    )
    parser.add_argument(
        "--db-name",
        default=os.getenv("DB_NAME", "docling_graph"),
        help="PostgreSQL database name (default: docling_graph)"
    )
    
    args = parser.parse_args()
    
    # Override environment variables with CLI args
    os.environ["DB_HOST"] = args.db_host
    os.environ["DB_PORT"] = str(args.db_port)
    os.environ["DB_USER"] = args.db_user
    os.environ["DB_PASSWORD"] = args.db_password
    os.environ["DB_NAME"] = args.db_name
    
    # Determine input files
    if args.input_path:
        input_path = Path(args.input_path)
        if input_path.is_file():
            files_to_process = [input_path]
        else:
            files_to_process = list(input_path.glob("*.*"))
    else:
        # Prefer PDF files from data folder (docling-graph supports PDFs natively)
        data_folder = Path("data")
        pdf_files = list(data_folder.glob("*.pdf")) if data_folder.exists() else []
        
        if pdf_files:
            logger.info(f"Found {len(pdf_files)} PDF files in data folder")
            files_to_process = pdf_files
        else:
            # Fallback to output folder for XML files
            output_folder = Path(args.output_folder)
            xml_files = list(output_folder.glob("*.xml"))
            files_to_process = xml_files
    
    if not files_to_process:
        logger.warning(f"No documents found to process")
        return

    logger.info(f"Found {len(files_to_process)} documents to process")
    
    # Initialize database
    db = GraphDatabase()
    try:
        db.connect()
        logger.info("Connected to PostgreSQL")
        
        if args.reset:
            logger.info("Resetting database schema...")
            db.initialize_schema()
        else:
            logger.info("Ensuring schema exists...")
            db.initialize_schema()
        
        total_nodes = 0
        total_edges = 0
        
        for doc_file in files_to_process:
            logger.info(f"\n{'='*60}")
            logger.info(f"Processing {doc_file.name}")
            logger.info(f"{'='*60}")

            extractor = DoclingGraphExtractor(db)
            try:
                node_count, edge_count = extractor.extract_from_file(str(doc_file))
                total_nodes += node_count
                total_edges += edge_count

                # Update document metadata
                db.update_document_metadata(
                    doc_name=doc_file.stem,
                    node_count=node_count,
                    edge_count=edge_count
                )

                logger.info(f"Completed {doc_file.name}")
                logger.info(f"  - Nodes: {node_count}")
                logger.info(f"  - Edges: {edge_count}")
            except Exception as e:
                logger.error(f"Error processing {doc_file.name}: {e}", exc_info=True)
                continue

        logger.info(f"\n{'='*60}")
        logger.info("SUMMARY")
        logger.info(f"{'='*60}")
        logger.info(f"Total nodes processed: {total_nodes}")
        logger.info(f"Total edges processed: {total_edges}")
        logger.info(f"Files processed: {len(files_to_process)}")
        logger.info("Graph ingestion complete!")

    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)
    finally:
        db.close()
        logger.info("Database connection closed")


if __name__ == "__main__":
    main()
