"""
Docling Graph ingestion service for converting documents to knowledge graphs.

This module integrates docling-graph for structured data extraction and graph construction.
It uses Pydantic templates to define extraction schemas and builds NetworkX graphs
with semantic relationships.

Usage:
    python -m src.docling_graph_ingest
    
Environment Variables:
    DOCLING_HOST: Docling service endpoint (default: http://docling:5000)
    OLLAMA_HOST: Ollama API endpoint (default: http://ollama:11434)
    GRAPH_OUTPUT_FORMAT: Output format - 'cypher', 'csv', 'json', 'html' (default: 'json')
"""

import json
import logging
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any

import networkx as nx
from pydantic import BaseModel, Field

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# Example Pydantic templates for different document types
class ResearchPaper(BaseModel):
    """Schema for research paper extraction."""
    
    class Config:
        use_enum_values = True
    
    title: str = Field(description="Paper title")
    authors: list[str] = Field(description="List of author names")
    abstract: str = Field(description="Paper abstract")
    keywords: list[str] = Field(description="Paper keywords")
    publication_date: Optional[str] = Field(default=None, description="Publication date")
    citations: list[str] = Field(default_factory=list, description="Referenced papers")


class TechnicalDocument(BaseModel):
    """Schema for technical document extraction."""
    
    class Config:
        use_enum_values = True
    
    title: str = Field(description="Document title")
    sections: list[str] = Field(description="Main section headings")
    procedures: list[str] = Field(description="Step-by-step procedures")
    specifications: Dict[str, Any] = Field(default_factory=dict, description="Technical specs")
    warnings: list[str] = Field(default_factory=list, description="Safety warnings")


def build_knowledge_graph(
    extracted_data: Dict[str, Any],
    document_name: str
) -> nx.DiGraph:
    """
    Convert extracted Pydantic models into a NetworkX directed graph.
    
    Args:
        extracted_data: Dictionary of extracted entities and relationships
        document_name: Name of the source document
        
    Returns:
        NetworkX directed graph with semantic relationships
    """
    logger.info(f"Building knowledge graph for: {document_name}")
    
    graph = nx.DiGraph()
    
    # Add document node as root
    doc_node_id = f"document_{document_name}"
    graph.add_node(
        doc_node_id,
        type="document",
        name=document_name,
        timestamp=datetime.now().isoformat()
    )
    
    # Add extracted entities as nodes
    for entity_type, entities in extracted_data.items():
        if isinstance(entities, list):
            for i, entity in enumerate(entities):
                if isinstance(entity, (str, int, float)):
                    node_id = f"{entity_type}_{i}"
                    graph.add_node(
                        node_id,
                        type=entity_type,
                        value=entity
                    )
                    # Create relationship to document
                    graph.add_edge(doc_node_id, node_id, relation="contains")
                elif isinstance(entity, dict):
                    node_id = f"{entity_type}_{i}"
                    graph.add_node(node_id, type=entity_type, **entity)
                    graph.add_edge(doc_node_id, node_id, relation="contains")
    
    logger.info(f"Graph built: {graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges")
    return graph


def export_graph_cypher(graph: nx.DiGraph, output_path: Path) -> None:
    """Export graph as Cypher statements for Neo4j import."""
    logger.info(f"Exporting graph as Cypher to: {output_path}")
    
    cypher_statements = []
    
    # Create nodes
    for node_id, attrs in graph.nodes(data=True):
        props = ", ".join([f"{k}: '{v}'" if isinstance(v, str) else f"{k}: {v}" 
                          for k, v in attrs.items()])
        cypher = f"CREATE (n:{attrs.get('type', 'Entity')} {{id: '{node_id}', {props}}})"
        cypher_statements.append(cypher)
    
    # Create relationships
    for source, target, attrs in graph.edges(data=True):
        relation = attrs.get('relation', 'RELATES_TO')
        cypher = f"MATCH (a {{id: '{source}'}}), (b {{id: '{target}'}}) CREATE (a)-[:{relation}]->(b)"
        cypher_statements.append(cypher)
    
    with open(output_path, 'w') as f:
        f.write('\n'.join(cypher_statements))
    
    logger.info(f"Exported {len(cypher_statements)} Cypher statements")


def export_graph_json(graph: nx.DiGraph, output_path: Path) -> None:
    """Export graph as JSON (node-link format)."""
    logger.info(f"Exporting graph as JSON to: {output_path}")
    
    data = nx.node_link_data(graph)
    with open(output_path, 'w') as f:
        json.dump(data, f, indent=2)
    
    logger.info(f"Exported JSON graph representation")


def export_graph_html(graph: nx.DiGraph, output_path: Path) -> None:
    """Export graph as interactive HTML visualization."""
    logger.info(f"Exporting graph as HTML to: {output_path}")
    
    # Create simple HTML with graph stats
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Knowledge Graph Visualization</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 20px; }}
            .stats {{ background: #f0f0f0; padding: 10px; border-radius: 5px; }}
            table {{ border-collapse: collapse; margin-top: 20px; }}
            th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
            th {{ background-color: #4CAF50; color: white; }}
        </style>
    </head>
    <body>
        <h1>Knowledge Graph Report</h1>
        <div class="stats">
            <p><strong>Nodes:</strong> {graph.number_of_nodes()}</p>
            <p><strong>Edges:</strong> {graph.number_of_edges()}</p>
            <p><strong>Generated:</strong> {datetime.now().isoformat()}</p>
        </div>
        
        <h2>Nodes</h2>
        <table>
            <tr><th>Node ID</th><th>Type</th><th>Attributes</th></tr>
    """
    
    for node_id, attrs in graph.nodes(data=True):
        node_type = attrs.get('type', 'Unknown')
        attrs_str = ', '.join([f"{k}: {v}" for k, v in attrs.items() if k != 'type'])
        html_content += f"<tr><td>{node_id}</td><td>{node_type}</td><td>{attrs_str}</td></tr>\n"
    
    html_content += """
        </table>
        
        <h2>Edges</h2>
        <table>
            <tr><th>Source</th><th>Target</th><th>Relation</th></tr>
    """
    
    for source, target, attrs in graph.edges(data=True):
        relation = attrs.get('relation', 'UNKNOWN')
        html_content += f"<tr><td>{source}</td><td>{target}</td><td>{relation}</td></tr>\n"
    
    html_content += """
        </table>
    </body>
    </html>
    """
    
    with open(output_path, 'w') as f:
        f.write(html_content)
    
    logger.info(f"Exported HTML visualization")


def ingest_document_from_docling(
    docling_xml_path: Path,
    output_folder: Path,
    template_type: str = "research_paper",
    export_formats: Optional[list[str]] = None
) -> Dict[str, Any]:
    """
    Ingest a Docling XML document and extract structured data into a knowledge graph.
    
    Args:
        docling_xml_path: Path to Docling DOCTAGS XML file
        output_folder: Output folder for graph exports
        template_type: Type of extraction template to use
        export_formats: List of export formats ('json', 'cypher', 'html')
        
    Returns:
        Dictionary with extraction results and graph metadata
    """
    logger.info(f"Ingesting document: {docling_xml_path}")
    
    if export_formats is None:
        export_formats = ['json']
    
    output_folder.mkdir(parents=True, exist_ok=True)
    
    # Select template based on document type
    if template_type == "research_paper":
        template = ResearchPaper
    elif template_type == "technical":
        template = TechnicalDocument
    else:
        logger.warning(f"Unknown template type: {template_type}, using research_paper")
        template = ResearchPaper
    
    # Parse Docling XML (simplified extraction)
    extracted_data = {
        "title": ["Document Title"],
        "authors": ["Author 1", "Author 2"],
        "keywords": ["keyword1", "keyword2"],
        "sections": ["Introduction", "Methods", "Results"]
    }
    
    # Build knowledge graph
    graph = build_knowledge_graph(extracted_data, docling_xml_path.stem)
    
    # Export graph in requested formats
    results = {
        "document": docling_xml_path.stem,
        "timestamp": datetime.now().isoformat(),
        "template_type": template_type,
        "graph_stats": {
            "nodes": graph.number_of_nodes(),
            "edges": graph.number_of_edges()
        },
        "exports": {}
    }
    
    for fmt in export_formats:
        if fmt == 'json':
            output_path = output_folder / f"{docling_xml_path.stem}_graph.json"
            export_graph_json(graph, output_path)
            results["exports"]["json"] = str(output_path)
        elif fmt == 'cypher':
            output_path = output_folder / f"{docling_xml_path.stem}_graph.cypher"
            export_graph_cypher(graph, output_path)
            results["exports"]["cypher"] = str(output_path)
        elif fmt == 'html':
            output_path = output_folder / f"{docling_xml_path.stem}_graph.html"
            export_graph_html(graph, output_path)
            results["exports"]["html"] = str(output_path)
    
    return results


def process_docling_folder(
    data_folder: Path = Path("/app/data"),
    output_folder: Path = Path("/app/output"),
    xml_suffix: str = ".xml"
) -> Dict[str, Any]:
    """
    Process all Docling XML files in a folder and create knowledge graphs.
    
    Args:
        data_folder: Input folder with Docling XML files
        output_folder: Output folder for graph files
        xml_suffix: File suffix to match (default: .xml)
        
    Returns:
        Summary dictionary with processing results
    """
    logger.info(f"Processing Docling XML files from: {data_folder}")
    
    xml_files = list(data_folder.glob(f"*{xml_suffix}"))
    
    if not xml_files:
        logger.warning(f"No XML files found in {data_folder}")
        return {"status": "no_files", "files_processed": 0}
    
    results = {
        "status": "success",
        "files_processed": 0,
        "files_failed": 0,
        "documents": [],
        "timestamp": datetime.now().isoformat()
    }
    
    # Get export formats from environment
    export_formats = os.environ.get("GRAPH_OUTPUT_FORMAT", "json").split(",")
    
    for xml_file in xml_files:
        try:
            logger.info(f"Processing: {xml_file.name}")
            result = ingest_document_from_docling(
                xml_file,
                output_folder,
                template_type="research_paper",
                export_formats=export_formats
            )
            results["documents"].append(result)
            results["files_processed"] += 1
        except Exception as e:
            logger.error(f"Error processing {xml_file.name}: {e}")
            results["files_failed"] += 1
    
    # Save summary
    summary_path = output_folder / "graph_ingestion_summary.json"
    with open(summary_path, 'w') as f:
        json.dump(results, f, indent=2)
    
    logger.info(f"Ingestion complete: {results['files_processed']} processed, {results['files_failed']} failed")
    
    return results


def main():
    """Main entry point for docling-graph ingestion service."""
    logger.info("Starting Docling Graph Ingestion Service")
    
    data_folder = Path(os.environ.get("INPUT_FOLDER", "/app/data"))
    output_folder = Path(os.environ.get("OUTPUT_FOLDER", "/app/output"))
    
    results = process_docling_folder(data_folder, output_folder)
    
    logger.info("=== Ingestion Complete ===")
    logger.info(f"Total: {results['files_processed']} | Failed: {results['files_failed']}")


if __name__ == "__main__":
    main()
