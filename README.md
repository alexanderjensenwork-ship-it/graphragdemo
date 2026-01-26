# Document Conversion Pipeline with Docling & Ollama

Convert PDF documents to markdown using IBM Granite Docling vision-language model running locally via Ollama.

## Overview

This project implements a document conversion pipeline that:
- Processes PDF files from the `data/` folder
- Uses Docling's VLM (Vision Language Model) pipeline with Ollama backend
- Converts documents to structured markdown format
- Generates a JSON summary with processing metrics
- Handles errors gracefully with detailed logging

## Architecture

```
data/
├── *.pdf                              # Input documents
└── (processed here)

src/
├── docling.py                         # Main conversion pipeline
├── requirements.txt                   # Python dependencies
└── __main__.py                        # Entry point (if needed)

output/
├── *.md                               # Converted documents
└── conversion_summary.json            # Processing metrics
```

## Setup

### Prerequisites

1. **Python 3.9+** with venv
2. **Ollama** installed and running locally
   - Download from: https://ollama.ai
   - Or use Docker: `docker run -d -p 11434:11434 ollama/ollama`

3. **Granite Docling Model** pulled in Ollama:
   ```bash
   ollama pull ibm/granite-docling:latest
   ```

### Installation

1. **Clone/navigate to the project:**
   ```bash
   cd d:\graphragdemo
   ```

2. **Create and activate virtual environment:**
   ```bash
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1  # Windows PowerShell
   # or
   source .venv/bin/activate     # Linux/macOS
   ```

3. **Install dependencies:**
   ```bash
   pip install -r src/requirements.txt
   ```

## Running the Pipeline

### 1. Start Ollama

Ensure Ollama is running with the granite-docling model available:

```bash
# Check available models
ollama list

# If granite-docling not listed, pull it:
ollama pull ibm/granite-docling:latest

# Start Ollama server (usually auto-starts)
# Default endpoint: http://localhost:11434/v1/chat/completions
```

### 2. Run the Conversion

```bash
# Using Python module syntax (recommended)
D:\graphragdemo\.venv\Scripts\python.exe -m src.docling

# Or direct script execution
D:\graphragdemo\.venv\Scripts\python.exe src/docling.py
```

### 3. Monitor Progress

The script logs in real-time:
- Number of PDFs found
- Processing status for each document
- Conversion time per document
- Success/failure summary

Example output:
```
INFO:root:Processing PDFs from: D:\graphragdemo\data
INFO:root:Found 1 PDF file(s) to process
INFO:root:[1/1] Converting: 2203.01017v2.pdf
INFO:root:[1/1] Saved: D:\graphragdemo\output\2203.01017v2.md (45.23s)

=== Conversion Complete ===
Total: 1 | Successful: 1 | Failed: 0
Summary saved to: D:\graphragdemo\output\conversion_summary.json
```

## Output

### Doctags Files
- Location: `output/*.xml`
- Content: Structured document tags with document element hierarchy preserved
- Format: Docling's native XML-based document format

### Summary JSON
- Location: `output/conversion_summary.json`
- Contains:
  - Timestamp of conversion run
  - Total files processed
  - Per-file status and processing time
  - Error details if any

Example:
```json
{
  "timestamp": "2026-01-25T14:30:45.123456",
  "data_folder": "D:\\graphragdemo\\data",
  "output_folder": "D:\\graphragdemo\\output",
  "total_files": 1,
  "successful": 1,
  "failed": 0,
  "files": [
    {
      "filename": "2203.01017v2.pdf",
      "status": "success",
      "processing_time": 45.23,
      "output_path": "D:\\graphragdemo\\output\\2203.01017v2.md"
    }
  ]
}
```

## Configuration

### Model Parameters

In `src/docling.py`, the `ollama_vlm_options()` function configures:

- **Model**: `ibm/granite-docling:latest`
  - Fast (~1 page/sec), 258M parameters
  - Optimized for document understanding
  
- **Prompt**: `"Convert this page to docling."`
  - Can be customized for different extraction goals

- **Response Format**: `ResponseFormat.DOCTAGS`
  - Options: `DOCTAGS` (structured, default), `MARKDOWN`, or `HTML`

- **Timeout**: 90 seconds per page
  - Increase if processing large documents

### Customization Examples

#### Change response format to markdown:
```python
def ollama_vlm_options(model: str, prompt: str):
    options = ApiVlmOptions(
        ...
        response_format=ResponseFormat.MARKDOWN,  # Human-readable format
    )
    return options
```

#### Use Granite Vision model instead:
```python
pipeline_options.vlm_options = ollama_vlm_options(
    model="granite3.2-vision:2b",
    prompt="Extract all text from this page.",
)
```

## Troubleshooting

### "Connection refused" error

**Problem**: `ConnectionError: http://localhost:11434`

**Solution**:
1. Verify Ollama is running
2. Check port 11434 is accessible
3. Test connection: `curl http://localhost:11434/api/tags`

### Model not found

**Problem**: `Model 'ibm/granite-docling:latest' not found`

**Solution**:
```bash
ollama pull ibm/granite-docling:latest
ollama list  # Verify it appears
```

### Slow processing

**Causes**:
- Large PDFs (>100 pages)
- Slow GPU or CPU processing
- Network latency to Ollama

**Solutions**:
- Use smaller model: `granite3-vision:2b`
- Increase timeout value
- Split large PDFs before processing

### Memory issues

**If Ollama runs out of memory**:
1. Reduce concurrent processing (process one at a time)
2. Use smaller model variant
3. Increase system RAM or swap

## API Endpoints

- **Ollama API**: `http://localhost:11434/v1/chat/completions`
- **Compatible with**: OpenAI-compatible API format
- **Default model endpoint**: `ibm/granite-docling:latest`

## Performance Notes

- **First run**: May download model (~500MB for granite-docling)
- **Typical speed**: 1-2 pages per second
- **Memory usage**: ~2-4GB (depends on model size)
- **Disk usage**: ~500MB for model weights + output files

## Advanced Usage

### Process with custom prompt:
```python
from src.docling import create_granite_docling_converter
from pathlib import Path

converter = create_granite_docling_converter()
custom_prompt = "Extract tables and headers from this page."
# Modify converter options as needed
```

### Programmatic integration:
```python
from src.docling import convert_document, create_granite_docling_converter
from pathlib import Path

converter = create_granite_docling_converter()
markdown = convert_document(converter, Path("document.pdf"))
print(markdown)
```

## Dependencies

- **docling[llm]**: Document conversion framework
- **python-dotenv**: Environment variable management
- **requests**: HTTP library for API calls

See `src/requirements.txt` for pinned versions.

## Documentation Links

- [Docling Documentation](https://docling-project.github.io/)
- [VLM Pipeline Examples](https://docling-project.github.io/docling/examples/minimal_vlm_pipeline/)
- [Ollama Model Library](https://ollama.ai/library)
- [IBM Granite Models](https://github.com/ibm-granite/granite-code-models)

## License

See LICENSE file if present.
