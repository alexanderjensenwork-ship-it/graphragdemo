# Document Conversion Pipeline Implementation Plan

## Stage 1: Configure Ollama Integration
**Goal**: Set up Ollama configuration for granite-docling model in docling.py
**Success Criteria**: 
- `configure_ollama_options()` function properly configured
- VlmPipelineOptions created with Ollama endpoint
- DocumentConverter initialized with VlmPipeline
**Tests**: Verify pipeline can be instantiated without errors
**Status**: Complete

## Stage 2: Create Main Conversion Script
**Goal**: Implement batch conversion of all PDFs in data/ folder
**Success Criteria**:
- Function iterates through all PDF files in data/
- Processes each document through VLM pipeline
- Logs progress and timing information
**Tests**: Run against 2203.01017v2.pdf, verify output
**Status**: Complete

## Stage 3: Add Error Handling & Logging
**Goal**: Robust error handling and progress tracking
**Success Criteria**:
- Graceful handling of conversion failures
- Detailed logging of each document's status
- Completion summary with success/failure counts
**Tests**: Verify all errors caught and logged appropriately
**Status**: Complete

## Stage 4: Implement Output Serialization
**Goal**: Save converted documents in structured format
**Success Criteria**:
- Converted documents saved to output/ directory
- Support for Markdown and JSON output formats
- Metadata preserved (filename, processing time, page count)
**Tests**: Verify output files created and contain expected structure
**Status**: Complete

## Stage 5: Update Dependencies & Documentation
**Goal**: Finalize requirements and create execution guide
**Success Criteria**:
- requirements.txt updated with all dependencies
- README or guide documents how to run the pipeline
- Ollama setup instructions included
**Tests**: Fresh venv install from requirements.txt succeeds
**Status**: Complete

## Stage 6: Implement Image Extraction
**Goal**: Extract images from PDFs using Docling's built-in capabilities
**Success Criteria**:
- Images extracted using `PdfPipelineOptions` with `generate_picture_images=True`
- Images saved with format: `{document}_page_{page:03d}_image_{sequence:02d}.png`
- Images organized in `output/images/{document}/` structure
- Image metadata tracked in conversion summary JSON
**Tests**: Verify images extracted and saved correctly
**Status**: Complete
