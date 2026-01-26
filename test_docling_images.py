#!/usr/bin/env python
"""Test image extraction with Docling's picture resources."""
from pathlib import Path
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

# Use PDF pipeline with image extraction enabled
pdf_pipeline_options = PdfPipelineOptions()
pdf_pipeline_options.images_scale = 2.0
pdf_pipeline_options.generate_page_images = True
pdf_pipeline_options.generate_picture_images = True

converter = DocumentConverter(
    format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_pipeline_options)}
)

pdf_path = Path('data/2203.01017v2.pdf')
print(f"Converting {pdf_path.name} with image extraction enabled...")
result = converter.convert(pdf_path)

print(f'Total pages: {len(result.document.pages)}')

total_images = 0
images_by_page = {}

for page_num, page in result.document.pages.items():
    # Check for picture resources
    picture_count = len(page.picture_resources) if hasattr(page, 'picture_resources') and page.picture_resources else 0
    
    if picture_count > 0:
        print(f'Page {page_num}: {picture_count} picture resource(s)')
        images_by_page[page_num] = picture_count
        total_images += picture_count

print(f'\n=== Results ===')
print(f'Total images found: {total_images}')
print(f'Pages with images: {list(images_by_page.keys())}')
print(f'Image extraction available: {total_images > 0}')
