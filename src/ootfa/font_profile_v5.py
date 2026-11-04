"""Native12px Medium font with logical-context OpenType glyph selection.

No outline scaling, mark removal or runtime allocation is involved. Individual
16x16 I4 cells retain measured bearings; historical font profiles stay frozen.
"""
from pathlib import Path
import hashlib
import json

from PIL import Image
import freetype

from .font import pack_i4, unpack_i4
from .font_profile_v4 import strengthen_i4
from .glyph_raster_v5 import GlyphRaster
from .shaping_v3 import base_glyphs, cluster_glyph_bank

MEDIUM_SHA256 = 'b986623e4ddef10755e04be39f8ea7bcb1dc08bfe8dd0aa6af395736f256ad4a'
POLICY = 'ootfa-logical-context-medium-native12-v5'


def measure_font(path, pixels, keys, *, gamma=.75):
    """Measure arbitrary comparison fonts; unsupported cells remain explicit.

    Callers must reject every used bad index. Production compile below rejects
    any bad cell and additionally pins the approved input and native size.
    """
    path = Path(path)
    raster = GlyphRaster(path, pixels)
    entries, bad, cells = [], {}, []
    try:
        for index, key in enumerate(keys):
            reason, sx, sy, advance, gids = None, 0, 0, 1, []
            cell = Image.new('L', (16, 16))
            try:
                guard, box, advance, gids = raster.glyph(key)
                left, top, right, bottom = box
                sx = -min(0, left)
                sy = min(max(0, -top-pixels), 16-bottom-pixels)
                if right+sx > 16 or bottom-top > 16 or not -16 <= sy <= 16:
                    reason = 'cell-over16px'
                else:
                    bounds = (40-sx, 40-pixels-sy, 56-sx, 56-pixels-sy)
                    cell = guard.crop(bounds)
                    # Independently prove that cropping retained ALL ink.
                    if sum(cell.histogram()[1:]) != sum(guard.histogram()[1:]):
                        reason = 'actual-ink-over16px'
            except ValueError as error:
                reason = str(error)
            if reason:
                bad[index] = reason
            packed = strengthen_i4(pack_i4(cell), gamma)
            ink = unpack_i4(packed).getbbox()
            entries.append({'index': index, 'character': key, 'advance': advance,
                            'texture_shift_x': sx, 'texture_shift_y': sy if reason is None else 0,
                            'ink_bbox': list(ink) if ink else None, 'offset': index*128,
                            'glyph_ids': gids})
            cells.append(packed)
    finally:
        raster.close()
    return {'format': 'ootfa-font-authoring-v1', 'native_rom_ready': False,
            'font_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'pixel_size': pixels, 'baseline': pixels, 'cell': [16, 16],
            'texture_format': 'I4', 'glyph_count': len(entries), 'glyphs': entries,
            'renderer': 'logical-context-HarfBuzz/FreeType', 'coverage_gamma': gamma,
            'disabled_features': ['liga', 'rlig', 'calt', 'clig', 'kern'],
            'freetype': '.'.join(map(str, freetype.version()))}, bad, b''.join(cells)


def compile_font_for_stream(font_path, output, logical_lines, *, max_pixel_size=12,
                            coverage_gamma=.75):
    if (hashlib.sha256(Path(font_path).read_bytes()).hexdigest() != MEDIUM_SHA256 or
            type(max_pixel_size) is not int or max_pixel_size != 12):
        raise ValueError('Use the pinned, unmodified Vazirmatn Medium12 profile')
    keys = base_glyphs() | set(map(chr, range(32, 127)))
    for line in logical_lines:
        keys.update(cluster_glyph_bank(line))
    keys = sorted((k for k in keys if len(k) == 1), key=ord) + sorted(k for k in keys if len(k) > 1)
    meta, bad, cells = measure_font(font_path, max_pixel_size, keys, gamma=coverage_gamma)
    if bad:
        raise ValueError('Font cannot represent complete cluster bank: ' + str(bad))
    meta.update(policy=POLICY, font_family='Vazirmatn', font_weight=500,
                weight_profile='Medium', geometry_policy='native-size-no-rescale-no-clip')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    (output/'font.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2)+'\n')
    (output/'glyphs.i4').write_bytes(cells)
    return meta
