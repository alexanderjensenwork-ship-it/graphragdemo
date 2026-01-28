#!/usr/bin/env python
"""
Graph extraction and vector storage pipeline.

Extracts nodes and relationships from Docling documents and stores them in PostgreSQL with pgvector.
Usage: python graph_ingest.py [--output-folder PATH] [--reset]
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


class DocumentGraphExtractor:
    """Extract graph structure from Docling documents."""

    def __init__(self, db: GraphDatabase):
        """Initialize with database connection."""
        self.db = db
        self.node_counter = 0
        self.edge_counter = 0
        self.nodes_map = {}  # Track created nodes

    def extract_from_docling_document(self, docling_doc) -> tuple:
        """Extract nodes and relationships from Docling document."""
        try:
            # Process all items in document
            all_texts = docling_doc.texts
            all_tables = docling_doc.tables
            all_pictures = docling_doc.pictures
            
            logger.info(f"Document has {len(all_texts)} texts, {len(all_tables)} tables, {len(all_pictures)} pictures")
            
            # Extract text nodes
            for idx, text_item in enumerate(all_texts):
                if not text_item.text or not text_item.text.strip():
                    continue
                    
                node_id = f"text_{idx}"
                label = text_item.text[:100] if text_item.text else "Text Item"
                
                self.db.insert_node(
                    node_id=node_id,
                    label=label,
                    node_type="text",
                    content=text_item.text,
                    metadata={"index": idx, "source": "text"}
                )
                self.nodes_map[node_id] = text_item.text
                self.node_counter += 1
            
            # Extract table nodes
            for idx, table_item in enumerate(all_tables):
                node_id = f"table_{idx}"
                label = f"Table {idx + 1}"
                
                # Try to get table text representation
                try:
                    table_text = str(table_item.text)[:500] if hasattr(table_item, 'text') else f"Table {idx + 1}"
                except:
                    table_text = f"Table {idx + 1}"
                
                self.db.insert_node(
                    node_id=node_id,
                    label=label,
                    node_type="table",
                    content=table_text,
                    metadata={"index": idx, "source": "table"}
                )
                self.nodes_map[node_id] = label
                self.node_counter += 1
            
            # Extract picture nodes
            for idx, picture_item in enumerate(all_pictures):
                node_id = f"picture_{idx}"
                label = f"Figure {idx + 1}"
                
                # Get picture description if available
                content = label
                if hasattr(picture_item, 'meta') and picture_item.meta:
                    if hasattr(picture_item.meta, 'description') and picture_item.meta.description:
                        content = picture_item.meta.description.text if hasattr(picture_item.meta.description, 'text') else label
                
                self.db.insert_node(
                    node_id=node_id,
                    label=label,
                    node_type="picture",
                    content=content,
                    metadata={"index": idx, "source": "picture"}
                )
                self.nodes_map[node_id] = label
                self.node_counter += 1
            
            # Create relationships between consecutive text items
            text_nodes = sorted([n for n in self.nodes_map if n.startswith("text_")])
            for i in range(len(text_nodes) - 1):
                self.db.insert_edge(
                    source_id=text_nodes[i],
                    target_id=text_nodes[i + 1],
                    relationship="follows",
                    metadata={"sequence": i}
                )
                self.edge_counter += 1

            logger.info(f"Extracted {self.node_counter} nodes and {self.edge_counter} edges from Docling document")
            return self.node_counter, self.edge_counter

        except Exception as e:
            logger.error(f"Error extracting from Docling document: {e}")
            raise

    def extract_from_file(self, file_path: str) -> tuple:
        """Extract nodes and relationships from Docling output (XML or JSON)."""
        try:
            from docling_core.types.doc.document import DoclingDocument
            
            file_path = str(file_path)
            logger.info(f"Loading Docling document from {file_path}")
            
            # Try to load as JSON first, then fall back to XML if that fails
            try:
                # Docling's load_from_json() expects a .json file or JSON file path
                if file_path.endswith('.json'):
                    doc = DoclingDocument.load_from_json(file_path)
                else:
                    # For XML, we'll parse it ourselves since Docling doesn't have direct XML loader
                    # The XML from Docling VLM pipeline is export_to_doctags() output
                    # For now, we'll extract basic structure from XML
                    logger.warning(f"XML file format - using basic extraction instead of full Docling parsing")
                    return self._extract_from_xml(file_path)
                
                return self.extract_from_docling_document(doc)

        except Exception as e:
            logger.error(f"Error parsing document: {e}")
            raise

    def _extract_from_xml(self, xml_path: str) -> tuple:
        """Extract nodes from Docling XML output (doctag format)."""
        import re
        
        try:
            with open(xml_path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
            
            # Extract text elements
            text_pattern = r'<text[^>]*>([^<]+)</text>'
            section_pattern = r'<section_header[^>]*>([^<]+)</section_header'
            table_pattern = r'<otsl[^>]*>(.*?)</otsl>'
            picture_pattern = r'<picture[^>]*>([^<]*)</picture>'
            
            node_id = 0
            
            # Extract section headers
            for match in re.finditer(section_pattern, content):
                section_text = match.group(1).strip()
                if section_text:
                    node_id_str = f"section_{node_id}"
                    self.db.insert_node(
                        node_id=node_id_str,
                        label=section_text[:100],
                        node_type="section",
                        content=section_text,
                        metadata={"source": "xml", "type": "section"}
                    )
                    self.nodes_map[node_id_str] = section_text
                    self.node_counter += 1
                    node_id += 1
            
            # Extract text blocks
            for match in re.finditer(text_pattern, content):
                text = match.group(1).strip()
                if text and len(text) > 3:  # Skip very short text
                    node_id_str = f"text_{node_id}"
                    self.db.insert_node(
                        node_id=node_id_str,
                        label=text[:100],
                        node_type="text",
                        content=text,
                        metadata={"source": "xml", "type": "text"}
                    )
                    self.nodes_map[node_id_str] = text
                    self.node_counter += 1
                    node_id += 1
            
            # Extract tables
            for match in re.finditer(table_pattern, content, re.DOTALL):
                node_id_str = f"table_{node_id}"
                self.db.insert_node(
                    node_id=node_id_str,
                    label=f"Table {node_id}",
                    node_type="table",
                    content="Table content",
                    metadata={"source": "xml", "type": "table"}
                )
                self.nodes_map[node_id_str] = f"Table {node_id}"
                self.node_counter += 1
                node_id += 1
            
            # Extract pictures
            for match in re.finditer(picture_pattern, content):
                node_id_str = f"picture_{node_id}"
                self.db.insert_node(
                    node_id=node_id_str,
                    label=f"Figure {node_id}",
                    node_type="picture",
                    content="Figure",
                    metadata={"source": "xml", "type": "picture"}
                )
                self.nodes_map[node_id_str] = f"Figure {node_id}"
                self.node_counter += 1
                node_id += 1
            
            # Create edges between consecutive items
            sorted_nodes = sorted(self.nodes_map.keys())
            for i in range(len(sorted_nodes) - 1):
                self.db.insert_edge(
                    source_id=sorted_nodes[i],
                    target_id=sorted_nodes[i + 1],
                    relationship="follows",
                    metadata={"sequence": i, "source": "xml"}
                )
                self.edge_counter += 1
            
            logger.info(f"Extracted {self.node_counter} nodes and {self.edge_counter} edges from XML")
            return self.node_counter, self.edge_counter

        except Exception as e:
            logger.error(f"Error extracting from XML: {e}", exc_info=True)
            raise


def main():
    """Main extraction and storage pipeline with CLI support."""
    parser = argparse.ArgumentParser(
        description="Extract document graph and store in PostgreSQL with pgvector"
    )
    parser.add_argument(
        "--output-folder",
        default=os.getenv("OUTPUT_FOLDER", "output"),
        help="Path to folder containing JSON files (default: output)"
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
    
    # Get output folder
    output_folder = Path(args.output_folder)
    xml_files = list(output_folder.glob("*.xml"))
    json_files = list(output_folder.glob("*.json"))
    
    # Prefer XML files from VLM output, but also accept JSON
    files_to_process = xml_files if xml_files else json_files

    if not files_to_process:
        logger.warning(f"No XML or JSON files found in {output_folder}")
        return

    logger.info(f"Found {len(files_to_process)} files to process")
    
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
        
        for json_file in json_files:
            logger.info(f"\n{'='*60}")
            logger.info(f"Processing {json_file.name}")
            logger.info(f"{'='*60}")

            extractor = DocumentGraphExtractor(db)
            try:
                node_count, edge_count = extractor.extract_from_json(str(json_file))
                total_nodes += node_count
                total_edges += edge_count

                # Update document metadata
                db.update_document_metadata(
                    doc_name=json_file.stem,
                    node_count=node_count,
                    edge_count=edge_count
                )

                logger.info(f"Completed {json_file.name}")
                logger.info(f"  - Nodes: {node_count}")
                logger.info(f"  - Edges: {edge_count}")
            except Exception as e:
                logger.error(f"Error processing {json_file.name}: {e}", exc_info=True)
                continue

        logger.info(f"\n{'='*60}")
        logger.info("SUMMARY")
        logger.info(f"{'='*60}")
        logger.info(f"Total nodes processed: {total_nodes}")
        logger.info(f"Total edges processed: {total_edges}")
        logger.info(f"Files processed: {len(json_files)}")
        logger.info("Graph ingestion complete!")

    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)
    finally:
        db.close()
        logger.info("Database connection closed")


if __name__ == "__main__":
    main()
