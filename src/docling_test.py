
import json
import logging
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests
from docling_core.types.doc.page import SegmentedPage
from dotenv import load_dotenv
from PIL import Image

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    VlmPipelineOptions,
)
from docling.datamodel.pipeline_options_vlm_model import ApiVlmOptions, ResponseFormat
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.pipeline.vlm_pipeline import VlmPipeline

### Example of ApiVlmOptions definitions

#### Using LM Studio or VLLM (OpenAI-compatible APIs)


# def openai_compatible_vlm_options(
#     model: str,
#     prompt: str,
#     format: ResponseFormat,
#     hostname_and_port,
#     temperature: float = 0.7,
#     max_tokens: int = 4096,
#     api_key: str = "",
#     skip_special_tokens=False,
# ):
#     headers = {}
#     if api_key:
#         headers["Authorization"] = f"Bearer {api_key}"

#     options = ApiVlmOptions(
#         url=f"http://{hostname_and_port}/v1/chat/completions",  # LM studio defaults to port 1234, VLLM to 8000
#         params=dict(
#             model=model,
#             max_tokens=max_tokens,
#             skip_special_tokens=skip_special_tokens,  # needed for VLLM
#         ),
#         headers=headers,
#         prompt=prompt,
#         timeout=90,
#         scale=2.0,
#         temperature=temperature,
#         response_format=format,
#     )
#     return options


#### Using LM Studio with OlmOcr model


def lms_olmocr_vlm_options(model: str):
    class OlmocrVlmOptions(ApiVlmOptions):
        def build_prompt(self, page: Optional[SegmentedPage]) -> str:
            if page is None:
                return self.prompt.replace("#RAW_TEXT#", "")

            anchor = [
                f"Page dimensions: {int(page.dimension.width)}x{int(page.dimension.height)}"
            ]

            for text_cell in page.textline_cells:
                if not text_cell.text.strip():
                    continue
                bbox = text_cell.rect.to_bounding_box().to_bottom_left_origin(
                    page.dimension.height
                )
                anchor.append(f"[{int(bbox.l)}x{int(bbox.b)}] {text_cell.text}")

            for image_cell in page.bitmap_resources:
                bbox = image_cell.rect.to_bounding_box().to_bottom_left_origin(
                    page.dimension.height
                )
                anchor.append(
                    f"[Image {int(bbox.l)}x{int(bbox.b)} to {int(bbox.r)}x{int(bbox.t)}]"
                )

            if len(anchor) == 1:
                anchor.append(
                    f"[Image 0x0 to {int(page.dimension.width)}x{int(page.dimension.height)}]"
                )

            # Original prompt uses cells sorting. We are skipping it for simplicity.

            raw_text = "\n".join(anchor)

            return self.prompt.replace("#RAW_TEXT#", raw_text)

        def decode_response(self, text: str) -> str:
            # OlmOcr trained to generate json response with language, rotation and other info
            try:
                generated_json = json.loads(text)
            except json.decoder.JSONDecodeError:
                return ""

            return generated_json["natural_text"]

    options = OlmocrVlmOptions(
        url="http://localhost:1234/v1/chat/completions",
        params=dict(
            model=model,
        ),
        prompt=(
            "Below is the image of one page of a document, as well as some raw textual"
            " content that was previously extracted for it. Just return the plain text"
            " representation of this document as if you were reading it naturally.\n"
            "Do not hallucinate.\n"
            "RAW_TEXT_START\n#RAW_TEXT#\nRAW_TEXT_END"
        ),
        timeout=90,
        scale=1.0,
        max_size=1024,  # from OlmOcr pipeline
        response_format=ResponseFormat.MARKDOWN,
    )
    return options


#### Using Ollama


def ollama_vlm_options(model: str, prompt: str):
    # Read Ollama host from environment
    # Default: check if running in Docker container, else use localhost
    # From host: http://localhost:11434 or http://host.docker.internal:11434
    # From Docker container on same network: http://ollama:11434
    ollama_host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    
    # Ensure proper URL format
    if not ollama_host.startswith("http://") and not ollama_host.startswith("https://"):
        ollama_host = f"http://{ollama_host}"
    
    logging.info(f"Using Ollama host: {ollama_host}")
    
    options = ApiVlmOptions(
        url=f"{ollama_host}/v1/chat/completions",
        params=dict(
            model=model,
        ),
        prompt=prompt,
        timeout=300,  # Increased timeout to 5 minutes for large documents
        scale=1.0,
        response_format=ResponseFormat.DOCTAGS,
    )
    return options


#### Using a cloud service like IBM watsonx.ai


def watsonx_vlm_options(model: str, prompt: str):
    load_dotenv()
    api_key = os.environ.get("WX_API_KEY")
    project_id = os.environ.get("WX_PROJECT_ID")

    def _get_iam_access_token(api_key: str) -> str:
        res = requests.post(
            url="https://iam.cloud.ibm.com/identity/token",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data=f"grant_type=urn:ibm:params:oauth:grant-type:apikey&apikey={api_key}",
        )
        res.raise_for_status()
        api_out = res.json()
        print(f"{api_out=}")
        return api_out["access_token"]

    options = ApiVlmOptions(
        url="https://us-south.ml.cloud.ibm.com/ml/v1/text/chat?version=2023-05-29",
        params=dict(
            model_id=model,
            project_id=project_id,
            parameters=dict(
                max_new_tokens=400,
            ),
        ),
        headers={
            "Authorization": "Bearer " + _get_iam_access_token(api_key=api_key),
        },
        prompt=prompt,
        timeout=60,
        response_format=ResponseFormat.MARKDOWN,
    )
    return options


### Usage and conversion

def create_granite_docling_converter():
    """Create a DocumentConverter configured for Ollama with granite-docling model."""
    
    # Configure the VLM pipeline. Enabling remote services allows HTTP calls to
    # locally hosted APIs (LM Studio, Ollama) or cloud services.
    # NOTE: Temporarily disable VLM to test basic PDF conversion
    pipeline_options = VlmPipelineOptions(
         enable_remote_services=True  # required when calling remote VLM endpoints
     )

    # Configure for Ollama with granite-docling model
    pipeline_options.vlm_options = ollama_vlm_options(
        model="ibm/granite-docling:latest",
        prompt="Convert this page to doctags.",
    )

    # Create the DocumentConverter with VLM pipeline
    doc_converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                pipeline_options=pipeline_options,
                pipeline_cls=VlmPipeline,
            )
        }
    )
    return doc_converter

    # Use basic converter without VLM for now
    #doc_converter = DocumentConverter()
    #return doc_converter


def extract_images_from_document(result, pdf_path: Path, output_folder: Path) -> dict:
    """Extract images from the converted document using docling's picture resources.
    
    TODO: Image extraction is a work-in-progress feature. 
    Docling can detect image locations but full extraction requires additional setup.
    This function is stubbed for future implementation.
    """
    images_info = {
        "pdf_file": pdf_path.name,
        "total_images": 0,
        "images": [],
    }
    
    # Stub: Image extraction disabled for now
    # Will be implemented in future version with proper picture_resources handling
    logging.info("Image extraction is disabled (stub feature for future implementation)")
    
    return images_info


def convert_document(converter: DocumentConverter, input_path: Path):
    """Convert a single document and return conversion result."""
    result = converter.convert(input_path)
    return result


def process_data_folder(data_folder: Path, output_folder: Path):
    """Process all PDF files in data folder with error handling and progress tracking."""
    logging.info(f"Processing PDFs from: {data_folder}")
    
    # Create output folder if it doesn't exist
    output_folder.mkdir(parents=True, exist_ok=True)
    
    # Create converter
    converter = create_granite_docling_converter()
    
    # Find all PDF files
    pdf_files = list(data_folder.glob("*.pdf"))
    if not pdf_files:
        logging.warning(f"No PDF files found in {data_folder}")
        return
    
    logging.info(f"Found {len(pdf_files)} PDF file(s) to process")
    
    # Track results
    results = {
        "timestamp": datetime.now().isoformat(),
        "data_folder": str(data_folder),
        "output_folder": str(output_folder),
        "total_files": len(pdf_files),
        "successful": 0,
        "failed": 0,
        "files": [],
    }
    
    # Process each PDF
    for idx, pdf_path in enumerate(pdf_files, 1):
        file_info = {
            "filename": pdf_path.name,
            "status": "failed",
            "error": None,
            "processing_time": 0,
            "images_extracted": 0,
        }
        
        try:
            logging.info(f"[{idx}/{len(pdf_files)}] Converting: {pdf_path.name}")
            start_time = time.time()
            
            result = convert_document(converter, pdf_path)
            
            # Export as doctags
            doctags_output = result.document.export_to_doctags()
            
            # Save doctags output
            output_path = output_folder / f"{pdf_path.stem}.xml"
            output_path.write_text(doctags_output, encoding="utf-8")
            
            # Extract and save images using docling's picture resources
            images_info = extract_images_from_document(result, pdf_path, output_folder)
            
            processing_time = time.time() - start_time
            
            file_info["status"] = "success"
            file_info["processing_time"] = processing_time
            file_info["output_path"] = str(output_path)
            file_info["images_extracted"] = images_info["total_images"]
            if images_info["total_images"] > 0:
                file_info["images_dir"] = str(output_folder / "images" / pdf_path.stem)
            
            logging.info(
                f"[{idx}/{len(pdf_files)}] Saved: {output_path} "
                f"({processing_time:.2f}s, {images_info['total_images']} images extracted)"
            )
            results["successful"] += 1
            
        except Exception as e:
            error_msg = f"{type(e).__name__}: {str(e)}"
            file_info["error"] = error_msg
            results["failed"] += 1
            logging.error(f"[{idx}/{len(pdf_files)}] Failed to convert {pdf_path.name}: {error_msg}")
        
        results["files"].append(file_info)
    
    # Save results summary
    summary_path = output_folder / "conversion_summary.json"
    summary_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    
    # Log summary
    logging.info(
        f"\n=== Conversion Complete ===\n"
        f"Total: {results['total_files']} | "
        f"Successful: {results['successful']} | "
        f"Failed: {results['failed']}\n"
        f"Summary saved to: {summary_path}"
    )


def main():
    logging.basicConfig(level=logging.INFO)

    # Set paths relative to this script
    script_dir = Path(__file__).parent
    data_folder = script_dir.parent / "data"
    output_folder = script_dir.parent / "output"
    
    process_data_folder(data_folder, output_folder)


if __name__ == "__main__":
    main()