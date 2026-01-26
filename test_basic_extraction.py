#!/usr/bin/env python
"""Test image extraction without VLM processing."""
import json
from pathlib import Path
from PIL import Image
from docling.document_converter import DocumentConverter
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfConversionOptions

# Use basic PDF conversion without VLM
converter = DocumentConverter(format_options={InputFormat.PDF: PdfConversionOptions()})

pdf_path = Path('data/2203.01017v2.pdf')
print(f"Converting {pdf_path.name} with basic PDF processing...")
result = converter.convert(pdf_path)

print(f'Total pages: {len(result.document.pages)}')
print(f'Pages type: {type(result.document.pages)}')

total_images = 0
images_by_page = {}

for page_num, page in result.document.pages.items():
    images = len(page.bitmap_resources) if hasattr(page, 'bitmap_resources') else 0
    if images > 0:
        print(f'Page {page_num}: {images} image(s)')
        images_by_page[page_num] = images
        total_images += images

print(f'\n=== Results ===')
print(f'Total images found: {total_images}')
print(f'Pages with images: {list(images_by_page.keys())}')
print(f'Image extraction available: {total_images > 0}')

# Test the extraction logic
if total_images > 0:
    images_dir = Path('test_output/images') / pdf_path.stem
    images_dir.mkdir(parents=True, exist_ok=True)
    
    image_count = 0
    for page_num, page in result.document.pages.items():
        if hasattr(page, 'bitmap_resources'):
            for resource in page.bitmap_resources:
                image_count += 1
                image_filename = f"{pdf_path.stem}_page_{page_num:03d}_image_{image_count:02d}.png"
                image_path = images_dir / image_filename
                
                try:
                    resource.pil_image.save(image_path, format="PNG")
                    print(f'Saved: {image_filename}')
                except Exception as e:
                    print(f'Error saving {image_filename}: {e}')
    
    print(f'\nImages saved to: {images_dir}')
