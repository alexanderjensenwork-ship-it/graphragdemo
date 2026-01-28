#!/usr/bin/env python
"""Test graph ingestion pipeline"""

import os
import sys

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from graph_ingest import GraphDatabase

# Test database connection
if __name__ == "__main__":
    db = GraphDatabase()
    
    print("Testing PostgreSQL connection...")
    try:
        db.connect()
        print("✓ Connected to PostgreSQL successfully")
        
        print("\nInitializing schema...")
        db.initialize_schema()
        print("✓ Schema initialized successfully")
        
        print("\nTesting node insertion...")
        node_id = db.insert_node(
            node_id="test_node_1",
            label="Test Node",
            node_type="test",
            content="This is a test node",
            metadata={"test": True}
        )
        print(f"✓ Node inserted with ID: {node_id}")
        
        print("\nTesting edge insertion...")
        node_id_2 = db.insert_node(
            node_id="test_node_2",
            label="Test Node 2",
            node_type="test",
            content="Second test node"
        )
        
        edge_id = db.insert_edge(
            source_id="test_node_1",
            target_id="test_node_2",
            relationship="test_link"
        )
        print(f"✓ Edge inserted with ID: {edge_id}")
        
        print("\nTesting document metadata...")
        db.update_document_metadata(
            doc_name="test_document",
            node_count=2,
            edge_count=1
        )
        print("✓ Document metadata updated")
        
        print("\n✅ All tests passed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
    finally:
        db.close()
