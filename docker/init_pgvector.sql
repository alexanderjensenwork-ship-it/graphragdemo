-- Initialize pgvector extension for PostgreSQL
-- This script installs pgvector and creates the necessary schema

-- Create pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create schema for docling graph
CREATE SCHEMA IF NOT EXISTS docling_graph;

SET search_path TO docling_graph;

-- Create nodes table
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

-- Create edges table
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

-- Create documents table for tracking
CREATE TABLE IF NOT EXISTS documents (
    id SERIAL PRIMARY KEY,
    doc_name VARCHAR(255) UNIQUE NOT NULL,
    doc_path TEXT,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    node_count INT DEFAULT 0,
    edge_count INT DEFAULT 0,
    metadata JSONB
);

CREATE INDEX IF NOT EXISTS idx_documents_name ON documents(doc_name);
