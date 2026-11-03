"""Reconstructed v3 metric generator; original ROM pixels remain private.

Measures complete occupied I4 bounds, independently of advance. Generated tables
are for the stock saved-name font, never Vazirmatn's ASCII approximations.
"""
import hashlib
import re

from ootfa.rom import FONT_DMA_INDEX, extract_dma_file, read_dma_table

BASE_SHA256 = 'c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506'
STOCK_FONT_SHA256 = '2b84863bec464eafae7220c663d9f9897503e173f79ed1090ff89147670e88b5'
MESSAGE_SOURCE_SHA256 = '3fa1499928a708a90981aeeffc923eaf339bb36fd022ebb4e5ea8a286fecc161'
NAME_CHARACTERS = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.- '


def i4_bounds(cell: bytes) -> list[int]:
    if len(cell) != 128:
        raise ValueError('A 16x16 I4 cell must contain exactly 128 bytes')
    occupied = [(i * 2 + half) for i, byte in enumerate(cell)
                for half, value in enumerate((byte >> 4, byte & 15)) if value]
    if not occupied:
        return [0, 0, 0, 0]
    return [min(p % 16 for p in occupied), min(p // 16 for p in occupied),
            max(p % 16 for p in occupied) + 1, max(p // 16 for p in occupied) + 1]


def name_extent(text: str, metrics: list[dict]) -> dict:
    if not 1 <= len(text) <= 8 or any(c not in NAME_CHARACTERS for c in text):
        raise ValueError('Expected 1..8 original saved-name characters')
    by_char = {row['character']: row for row in metrics}
    pen = 0
    boxes = []
    for character in text:
        row = by_char[character]
        left, top, right, bottom = row['ink_bbox']
        if right > left and bottom > top:
            boxes.append((pen + left, top, pen + right, bottom))
        pen += row['advance']
    ink = ([min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)] if boxes else [0,0,0,0])
    return {'advance':pen, 'ink_bbox':ink, 'occupied_width':max(pen, ink[2])}


def derive_name_metrics(rom: bytes, message_source: str) -> dict:
    if hashlib.sha256(rom).hexdigest() != BASE_SHA256:
        raise ValueError('Stock NAME metrics require original big-endian USA1.0 ROM')
    if hashlib.sha256(message_source.encode('utf-8')).hexdigest() != MESSAGE_SOURCE_SHA256:
        raise ValueError('Stock NAME metrics require the pinned original message source')
    font = extract_dma_file(rom, read_dma_table(rom)[FONT_DMA_INDEX])
    if hashlib.sha256(font).hexdigest() != STOCK_FONT_SHA256:
        raise ValueError('Unexpected original USA stock font')
    block = re.search(r'f32 sFontWidths\[144\]\s*=\s*\{(.*?)\};', message_source, re.S)
    if not block:
        raise ValueError('Missing stock width table')
    clean = re.sub(r'/\*.*?\*/|//[^\n]*', '', block[1], flags=re.S)
    # The pinned table has one regional branch after ASCII. Select NTSC,
    # rather than counting both C-preprocessor alternatives as two widths.
    clean = re.sub(r'#if OOT_NTSC\s*(.*?)#else\s*.*?#endif', r'\1', clean, flags=re.S)
    if '#' in clean:
        raise ValueError('Unexpected conditional stock width table')
    widths = [float(x) for x in re.findall(r'([0-9]+\.[0-9]+)f', clean)]
    if len(widths) != 144:
        raise ValueError('Unexpected stock width count')
    metrics = [{'character':chr(code), 'advance':6 if code == 32 else int(widths[code-32]),
                'ink_bbox':i4_bounds(font[(code-32)*128:(code-31)*128])}
               for code in range(32,127)]
    return {'format':'ootfa-stock-name-ink-metrics-v1', 'rom_sha256':BASE_SHA256,
            'font_dma_index':FONT_DMA_INDEX, 'stock_font_sha256':STOCK_FONT_SHA256,
            'allowed_name_characters':NAME_CHARACTERS, 'metrics':metrics,
            'scope':'I4 colored ink and advance; unchanged stock shadow uses a separate 1px outer border',
            'shadow_policy':{'offset':1,'direction':'right/down','allowance_pixels':1,
                             'per_character_advance_expanded':False,'in_game_observed':False}}
