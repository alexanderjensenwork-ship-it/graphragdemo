# GraphRAG Vector Database Implementation

This document describes the vector database setup for storing document relationships in PostgreSQL with pgvector support.

## Architecture

### Components

1. **PostgreSQL Database** (port 5432)
   - Vector database powered by pgvector extension
   - Stores nodes, edges, and document metadata
   - IVF-based indexes for efficient similarity search

2. **Python Ingestion Pipeline** (`src/graph_ingest.py`)
   - Extracts nodes and relationships from docling XML output
   - Generates vector embeddings via Ollama
   - Stores graph data in PostgreSQL

3. **Embedding Model** (`nomic-embed-text`)
   - 384-dimensional vector embeddings
   - Used for semantic similarity search
   - Optional (database works without embeddings)

## Database Schema

### Tables

#### `nodes`
Stores document nodes/entities extracted from documents.

```sql
CREATE TABLE nodes (
    id SERIAL PRIMARY KEY,
    node_id VARCHAR(255) UNIQUE NOT NULL,
    label VARCHAR(255) NOT NULL,
    node_type VARCHAR(100),
    content TEXT,
    embedding vector(384),  -- 384-dimensional embeddings
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

Indexes:
- `idx_nodes_label`: Fast label lookups
- `idx_nodes_type`: Filter by node type
- `idx_nodes_embedding`: IVF-based vector similarity search

#### `edges`
Stores relationships between nodes.

```sql
CREATE TABLE edges (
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
```

Indexes:
- `idx_edges_source`: Fast source lookups
- `idx_edges_target`: Fast target lookups
- `idx_edges_rel`: Filter by relationship type
- `idx_edges_embedding`: Vector similarity search

#### `documents`
Tracks document processing metadata.

```sql
CREATE TABLE documents (
    id SERIAL PRIMARY KEY,
    doc_name VARCHAR(255) UNIQUE NOT NULL,
    doc_path TEXT,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    node_count INT DEFAULT 0,
    edge_count INT DEFAULT 0,
    metadata JSONB
);
```

## Setup Instructions

### 1. Start PostgreSQL Service

```bash
docker-compose -f docker-compose.services.yml up -d postgres
```

### 2. Verify Database Connection

```bash
python test_graph_ingest.py
```

### 3. Configure Environment Variables

The API service expects these environment variables:

```env
DB_HOST=postgres
DB_PORT=5432
DB_USER=docling
DB_PASSWORD=docling_secure_pass
DB_NAME=docling_graph
OLLAMA_HOST=http://ollama:11434
```

## Usage

### Basic Graph Ingestion

```python
from src.graph_ingest import GraphDatabase, DocumentGraphExtractor

# Initialize database
db = GraphDatabase()
db.connect()
db.initialize_schema()

# Extract from document
extractor = DocumentGraphExtractor(db)
node_count, edge_count = extractor.extract_from_xml("output/document.xml")

# Update tracking
db.update_document_metadata("document", node_count, edge_count)

db.close()
```

### Vector Search

Query similar nodes by embedding:

```sql
SELECT id, label, (embedding <=> query_vector) AS distance
FROM nodes
ORDER BY embedding <=> query_vector
LIMIT 10;
```

### Query Relationships

Find all outgoing edges from a node:

```sql
SELECT e.*, t.label as target_label
FROM edges e
JOIN nodes t ON e.target_id = t.node_id
WHERE e.source_id = 'node_123'
ORDER BY e.created_at DESC;
```

## Embedding Generation

The system uses Ollama with the `nomic-embed-text` model for generating embeddings:

- **Model**: `nomic-embed-text`
- **Dimension**: 384
- **Optional**: If Ollama is unavailable, nodes are stored without embeddings

### Download the Model

```bash
docker exec ollama-server ollama pull nomic-embed-text
```

## Performance Notes

### Index Configuration

IVF indexes are configured with `lists=100` for optimal performance:
- Lists parameter controls IVF clustering
- Tune based on dataset size:
  - Small (<100k): lists=50
  - Medium (100k-1m): lists=100
  - Large (>1m): lists=200

### Query Optimization

For best performance:
1. Use vector indexes for similarity searches
2. Create composite indexes for common filters
3. Monitor index health with `REINDEX`
4. Batch inserts into transactions

## Testing

Run the test suite:

```bash
python test_graph_ingest.py
```

This verifies:
- PostgreSQL connectivity
- Schema creation
- Node insertion
- Edge insertion
- Document metadata tracking

## Troubleshooting

### Connection Issues

```
Error: connection refused
```
Check PostgreSQL is running:
```bash
docker-compose -f docker-compose.services.yml ps
```

### Extension Not Found

```
ERROR: extension "vector" is not available
```
The pgvector extension is compiled into the Dockerfile. Rebuild the image:
```bash
docker-compose -f docker-compose.services.yml build --no-cache postgres
```

### Embedding Errors

If Ollama is unavailable, embeddings are skipped (optional):
```
WARNING: Could not connect to Ollama for embeddings
```

The database still works; just without semantic search capability.

## Future Enhancements

1. **Batch Operations**: Optimize bulk inserts
2. **Distance Metrics**: Support L2, cosine, inner product
3. **Relationship Types**: Structured relationship extraction
4. **Graph Traversal**: GraphQL/Cypher query support
5. **Analytics**: Node centrality, community detection
