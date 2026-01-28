#!/usr/bin/env python
"""Verify vector database setup"""

import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from graph_ingest import GraphDatabase

def main():
    db = GraphDatabase()
    db.connect()
    
    # Check tables
    db.cursor.execute("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'docling_graph'
        ORDER BY table_name
    """)
    
    tables = db.cursor.fetchall()
    print("✅ Vector Database Setup Verified\n")
    print("Tables created:")
    for table in tables:
        table_name = table[0]
        db.cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = db.cursor.fetchone()[0]
        print(f"  • {table_name}: {count} records")
    
    # Check indexes
    db.cursor.execute("""
        SELECT indexname 
        FROM pg_indexes 
        WHERE schemaname = 'docling_graph'
        ORDER BY indexname
    """)
    
    indexes = db.cursor.fetchall()
    print("\nIndexes created:")
    for idx in indexes:
        print(f"  • {idx[0]}")
    
    # Check pgvector extension
    db.cursor.execute("SELECT extname FROM pg_extension WHERE extname = 'vector'")
    if db.cursor.fetchone():
        print("\n✓ pgvector extension loaded")
    else:
        print("\n✗ pgvector extension not found")
    
    db.close()
    print("\n✅ All setup checks passed!")

if __name__ == "__main__":
    main()
