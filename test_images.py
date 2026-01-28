#!/usr/bin/env python
"""Test script to verify image extraction from PDF."""
from pathlib import Path
from src.docling_test import create_granite_docling_converter

converter = create_granite_docling_converter()
pdf_path = Path('data/2203.01017v2.pdf')

print("Converting document...")
result = converter.convert(pdf_path)

print(f'Total pages: {len(result.document.pages)}')
print(f'Pages type: {type(result.document.pages)}')
print(f'Pages keys: {list(result.document.pages.keys())[:5]}...')

total_images = 0
for page_num, page in result.document.pages.items():
    images = len(page.bitmap_resources) if hasattr(page, 'bitmap_resources') else 0
    if images > 0:
        print(f'Page {page_num}: {images} image(s)')
        total_images += images

print(f'\nTotal images found: {total_images}')
print(f'Image extraction available: {total_images > 0}')

