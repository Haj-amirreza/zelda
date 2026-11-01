#!/usr/bin/env python3
"""Independent Persian title assets and exact-source En_Mag adapter."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

from PIL import Image, ImageDraw, ImageFilter, ImageFont, features, __version__ as PILLOW_VERSION

ROOT = Path(__file__).resolve().parents[2]
SOURCE_REVISION = '14759abf9abb4295de142cdc1452998630ea70fb'
ACTOR = Path('src/overlays/actors/ovl_En_Mag/z_en_mag.c')
XML = Path('assets/xml/objects/object_mag.xml')
EXTRACTED = Path('extracted/ntsc-1.0/assets/objects/object_mag')
FONT = ROOT / 'assets/fonts/Vazirmatn-Regular.ttf'
SOURCE_HASHES = {
    str(ACTOR): '9171a1be3cdb2446d55f9a8d11468686af3846c6e8bd79a8bd9ede58a2cf1eb5',
    str(XML): '0b3c04dee33cc3bbbef792a58ed13c1c9d04f14f2b0de6faf9a929b032e1aebe',
    str(EXTRACTED / 'gTitleZeldaShieldLogoTex.rgba32.png'):
        '5bda5cae3e7beec7970705f2302bae89c0b9794cc776815d8d498fffc9d5af41',
}
FONT_SHA256 = 'b69fd4c680b8f3f225feabcc655a2c585d97627b8f5f5c0f9985e894069f3a56'
TEXTS = {
    'title': 'افسانهٔ زلدا',
    'subtitle': 'اوکارینای زمان',
    'press_start': 'دکمهٔ Start را بزنید',
    'no_controller': 'دسته وصل نیست',
}
RUNTIME = {
    'subtitle': ('sOotfaTitleSubtitleTex', 160, 24, 80, 142, 20),
    'press_start': ('sOotfaTitlePressStartTex', 160, 24, 80, 170, 18),
    'no_controller': ('sOotfaTitleNoControllerTex', 160, 24, 80, 170, 18),
}


def expected_assets() -> dict:
    result = {'gTitleZeldaShieldLogoTex': ('rgba32', 160, 160, '0x300'),
              'gTitleTheLegendOfTextTex': ('i8', 72, 8, '0x1E700'),
              'gTitleOcarinaOfTimeTMTextTex': ('i8', 96, 8, '0x1E940')}
    for row in range(3):
        for col in range(3):
            result[f'gTitleEffectMask{row}{col}Tex'] = (
                'i4', 64, 64, hex(0x19B00 + (row*3+col)*0x800))
    for symbol, width, height, _left, _top, _size in RUNTIME.values():
        result[symbol] = ('i8', width, height, None)
    return result


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_source(source: Path) -> None:
    for relative, expected in SOURCE_HASHES.items():
        path = source / relative
        if path.is_symlink() or sha(path) != expected:
            raise ValueError('Unsupported pinned source: ' + relative)
    if sha(FONT) != FONT_SHA256 or not features.check('raqm'):
        raise ValueError('Expected exact Vazirmatn font and Pillow RAQM')


def private_destination(path: Path) -> Path:
    path = path.resolve()
    if not path.is_relative_to(ROOT / 'private') or not path.name.startswith('title-v08-'):
        raise ValueError('Title outputs must be under private/title-v08-*')
    return path


def render_text(text: str, width: int, height: int, size: int) -> tuple[Image.Image, dict]:
    font = ImageFont.truetype(str(FONT), size, layout_engine=ImageFont.Layout.RAQM)
    bbox = font.getbbox(text, direction='rtl', language='fa', stroke_width=0)
    ink_width, ink_height = bbox[2] - bbox[0], bbox[3] - bbox[1]
    if ink_width > width - 4 or ink_height > height - 2:
        raise ValueError('Text does not fit at its native font size: ' + text)
    image = Image.new('L', (width, height))
    x = (width - ink_width) // 2 - bbox[0]
    y = (height - ink_height) // 2 - bbox[1]
    ImageDraw.Draw(image).text((x, y), text, font=font, fill=255, direction='rtl', language='fa')
    actual = image.getbbox()
    if actual is None or min(actual[:2]) < 1 or actual[2] > width - 1 or actual[3] > height - 1:
        raise ValueError('Clipped RAQM title text')
    return image, {'logical': text, 'font_size': size, 'canvas': [width, height],
                   'ink_bbox': list(actual), 'direction': 'rtl', 'language': 'fa',
                   'rescaled': False, 'manual_bidi': False, 'manual_shaping': False}


def encode_texture(image: Image.Image, fmt: str) -> bytes:
    if fmt == 'rgba32':
        return image.convert('RGBA').tobytes()
    data = image.convert('L').tobytes()
    if fmt == 'i8':
        return data
    if fmt == 'i4':
        if len(data) % 2:
            raise ValueError('I4 requires a whole byte count')
        return bytes(((data[i] >> 4) << 4) | (data[i + 1] >> 4) for i in range(0, len(data), 2))
    raise ValueError('Unsupported title format')


def inc_text(data: bytes) -> str:
    if len(data) % 8:
        raise ValueError('Texture must have u64 alignment')
    return '\n'.join('    ' + ', '.join('0x' + data[i:i+8].hex().upper()
            for i in range(row, min(row + 32, len(data)), 8)) + ','
            for row in range(0, len(data), 32)) + '\n'


def inc_bytes(path: Path) -> bytes:
    text = path.read_text()
    tokens = re.findall(r'0x([0-9a-fA-F]{16})\b', text)
    return bytes.fromhex(''.join(tokens))


def patch_source(original: str) -> str:
    if hashlib.sha256(original.encode()).hexdigest() != SOURCE_HASHES[str(ACTOR)]:
        raise ValueError('En_Mag source hash differs')
    include = '#include "assets/objects/object_mag/object_mag.h"'
    if original.count(include) != 1:
        raise ValueError('Title include anchor differs')
    result = original.replace(include, include + '\n#include "ootfa_title_fa_v1.inc"')
    start = result.index('    static u8 noControllerFontIndices[] = {')
    end = result.index('    static void* effectMaskTextures[]', start)
    result = result[:start] + result[end:]
    draw_start = result.index('void EnMag_DrawInner(')
    result = result[:draw_start] + result[draw_start:].replace('    Font* font = &this->font;\n', '', 1)
    for line in [
        '        EnMag_DrawTextureI8(&gfx, gTitleTheLegendOfTextTex, 72, 8, 154 + LOGO_X_SHIFT, 73, 72, 8, 1024, 1024);',
        '        EnMag_DrawTextureI8(&gfx, gTitleTheLegendOfTextTex, 72, 8, 153 + LOGO_X_SHIFT, 72, 72, 8, 1024, 1024);',
    ]:
        if result.count(line) != 1:
            raise ValueError('Legend draw anchor differs')
        result = result.replace(line, '        /* Persian complete title is integrated into the 160x160 logo. */')
    for x, y, sx, sy in [(152, 127, 81, 143), (151, 126, 80, 142)]:
        old = f'        EnMag_DrawTextureI8(&gfx, gTitleOcarinaOfTimeTMTextTex, 96, 8, {x} + LOGO_X_SHIFT, {y}, 96, 8, 1024, 1024);'
        new = f'        EnMag_DrawTextureI8(&gfx, sOotfaTitleSubtitleTex, 160, 24, {sx} + LOGO_X_SHIFT, {sy}, 160, 24, 1024, 1024);'
        if result.count(old) != 1:
            raise ValueError('Subtitle draw anchor differs')
        result = result.replace(old, new)
    start = result.index('    if (gSaveContext.fileNum == 0xFEDC) {', result.index('void EnMag_DrawInner'))
    end = result.index('    if (textFadeDirection != 0) {', start)
    result = result[:start] + '''    /* Keep original controller detection, reveal threshold and pulse timing. */
    if ((gSaveContext.fileNum == 0xFEDC) || (this->copyrightAlpha >= 200.0f)) {
        void* prompt = (gSaveContext.fileNum == 0xFEDC) ?
            (void*)sOotfaTitleNoControllerTex : (void*)sOotfaTitlePressStartTex;
        textAlpha = textFadeTimer * 10;
        if (textAlpha >= 255) {
            textAlpha = 255;
        }
        gDPPipeSync(gfx++);
        gDPSetCombineLERP(gfx++, 0, 0, 0, PRIMITIVE, TEXEL0, 0, PRIMITIVE, 0,
                          0, 0, 0, PRIMITIVE, TEXEL0, 0, PRIMITIVE, 0);
        gDPSetPrimColor(gfx++, 0, 0, 0, 0, 0, textAlpha);
        EnMag_DrawTextureI8(&gfx, prompt, 160, 24, 81, YREG(10) + 171, 160, 24, 1024, 1024);
        gDPPipeSync(gfx++);
        if (gSaveContext.fileNum == 0xFEDC) {
            gDPSetPrimColor(gfx++, 0, 0, 100, 255, 255, textAlpha);
        } else {
            gDPSetPrimColor(gfx++, 0, 0, YREG(4), YREG(5), YREG(6), textAlpha);
        }
        EnMag_DrawTextureI8(&gfx, prompt, 160, 24, 80, YREG(10) + 170, 160, 24, 1024, 1024);
    }

''' + result[end:]
    return result


def generate(source: Path, output: Path) -> dict:
    checked_source(source)
    output = private_destination(output)
    output.mkdir(parents=True, exist_ok=True)
    if (output / 'manifest.json').exists():
        raise FileExistsError('Generate into a fresh title directory')
    entries = []
    def save(symbol, image, fmt, offset=None, target=None, metrics=None):
        stem = symbol + '.' + fmt
        png, binary = output / (stem + '.png'), output / (stem + '.bin')
        image.save(png)
        data = encode_texture(image, fmt)
        binary.write_bytes(data)
        (output / (stem + '.inc.c')).write_text(inc_text(data))
        entry = {'symbol': symbol, 'format': fmt, 'width': image.width, 'height': image.height,
                 'png': png.name, 'binary': binary.name, 'inc': stem + '.inc.c',
                 'png_sha256': sha(png), 'binary_sha256': sha(binary),
                 'byte_length': len(data), 'asset_file': 'object_mag' if target else 'ovl_En_Mag',
                 'segment_offset': offset, 'target_png': str(target) if target else None}
        if metrics:
            entry['metrics'] = metrics
        entries.append(entry)
        return entry
    original = Image.open(source / EXTRACTED / 'gTitleZeldaShieldLogoTex.rgba32.png').convert('RGBA')
    logo = original.copy()
    # Opaque plaque covers every original English letter and TM pixel. The
    # untouched outer shield/sword pixels remain byte-identical outside it.
    plaque = (16, 49, 156, 123)
    draw = ImageDraw.Draw(logo)
    draw.rectangle(plaque, fill=(14, 22, 40, 255))
    draw.rectangle((18, 51, 154, 121), outline=(164, 144, 79, 255), width=1)
    title, metrics = render_text(TEXTS['title'], 136, 52, 29)
    title_rgba = Image.new('RGBA', title.size, (240, 221, 132, 255))
    title_rgba.putalpha(title)
    logo.alpha_composite(title_rgba, (18, 61))
    save('gTitleZeldaShieldLogoTex', logo, 'rgba32', '0x300',
         EXTRACTED / 'gTitleZeldaShieldLogoTex.rgba32.png', metrics)
    # Build flame silhouette from clean outer fragments and new glyphs, not
    # from the opaque plaque, and shape once before slicing 64x64 mask tiles.
    silhouette = original.getchannel('A')
    ImageDraw.Draw(silhouette).rectangle(plaque, fill=0)
    silhouette.paste(title, (18, 61))
    whole_mask = Image.new('L', (192, 192))
    whole_mask.paste(silhouette, (16, 20))
    whole_mask = whole_mask.filter(ImageFilter.GaussianBlur(5))
    whole_mask = whole_mask.point(lambda v: min(255, v * 2))
    for row in range(3):
        for col in range(3):
            symbol = f'gTitleEffectMask{row}{col}Tex'
            mask = whole_mask.crop((col*64, row*64, col*64+64, row*64+64))
            save(symbol, mask, 'i4', hex(0x19B00 + (row*3+col)*0x800),
                 EXTRACTED / (symbol + '.i4.png'))
    for key, (symbol, width, height, left, top, size) in RUNTIME.items():
        image, metrics = render_text(TEXTS[key], width, height, size)
        metrics['screen_rect'] = [left, top, left+width, top+height]
        save(symbol, image, 'i8', metrics=metrics)
    # The obsolete eight-pixel English assets are zeroed as a defense against
    # an accidentally retained callsite; they are not Persian texture targets.
    save('gTitleTheLegendOfTextTex', Image.new('L', (72, 8)), 'i8', '0x1E700',
         EXTRACTED / 'gTitleTheLegendOfTextTex.i8.png')
    save('gTitleOcarinaOfTimeTMTextTex', Image.new('L', (96, 8)), 'i8', '0x1E940',
         EXTRACTED / 'gTitleOcarinaOfTimeTMTextTex.i8.png')
    include = ''
    for entry in entries:
        if entry['target_png'] is None:
            include += f"static u64 {entry['symbol']}[] = {{\n" + (output / entry['inc']).read_text() + '};\n'
    (output / 'ootfa_title_fa_v1.inc').write_text(include)
    patched = patch_source((source / ACTOR).read_text())
    (output / 'z_en_mag.c').write_text(patched)
    # Preview is a composited layout artifact, not an emulator screenshot.
    preview = Image.new('RGBA', (320, 240), (32, 52, 68, 255))
    preview.alpha_composite(logo, (80, 20))
    for key in ('subtitle', 'press_start'):
        symbol, width, height, left, top, size = RUNTIME[key]
        mask = Image.open(output / (symbol + '.i8.png')).convert('L')
        color = Image.new('RGBA', mask.size, (236, 224, 155, 255))
        color.putalpha(mask)
        preview.alpha_composite(color, (left, top))
    preview.save(output / 'preview-layout.png')
    # A separate preview exercises the mutually exclusive controller branch.
    preview_nc = preview.copy()
    ImageDraw.Draw(preview_nc).rectangle((80, 170, 240, 194), fill=(32, 52, 68, 255))
    mask = Image.open(output / 'sOotfaTitleNoControllerTex.i8.png').convert('L')
    color = Image.new('RGBA', mask.size, (100, 255, 255, 255))
    color.putalpha(mask)
    preview_nc.alpha_composite(color, (80, 170))
    preview_nc.save(output / 'preview-no-controller-layout.png')
    manifest = {'format': 'ootfa-title-fa-v1', 'source_revision': SOURCE_REVISION,
                'version': 'ntsc-1.0', 'region': 'US', 'source_hashes': SOURCE_HASHES,
                'font_sha256': FONT_SHA256, 'texts': TEXTS,
                'renderer': {'pillow': PILLOW_VERSION, 'raqm': features.version_feature('raqm'),
                             'freetype': features.version_module('freetype2')},
                'coverage': ['title.zelda_logo', 'title.legend', 'title.subtitle',
                             'title.press_start', 'title.no_controller'],
                'source_patch_sha256': sha(output / 'z_en_mag.c'),
                'runtime_include_sha256': sha(output / 'ootfa_title_fa_v1.inc'),
                'original_art_retention': 'Original outer shield/sword fragments retained; central English lettering and covered shield interior replaced by Persian plaque.',
                'plaque_rect': list(plaque), 'entries': entries,
                'validation': {'converter': 'unrun', 'rom_readback': 'unrun', 'emulator': 'unrun',
                               'preview': 'generated composited layout; requires visual inspection'}}
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    return manifest


def validate_assets(source: Path, assets: Path, expected_manifest_sha: str) -> dict:
    checked_source(source)
    if sha(assets / 'manifest.json') != expected_manifest_sha:
        raise ValueError('Explicit title manifest hash differs')
    manifest = json.loads((assets / 'manifest.json').read_text())
    if (manifest['format'] != 'ootfa-title-fa-v1' or manifest['source_hashes'] != SOURCE_HASHES
            or manifest['texts'] != TEXTS or manifest['font_sha256'] != FONT_SHA256):
        raise ValueError('Title manifest provenance differs')
    expected = expected_assets()
    if (len(manifest['entries']) != len(expected)
            or {entry['symbol'] for entry in manifest['entries']} != set(expected)):
        raise ValueError('Title asset identities differ')
    for entry in manifest['entries']:
        identity = (entry['format'], entry['width'], entry['height'], entry['segment_offset'])
        if identity != expected[entry['symbol']]:
            raise ValueError('Title asset geometry/offset differs')
        expected_target = (str(EXTRACTED / (entry['symbol'] + '.' + entry['format'] + '.png'))
                           if entry['segment_offset'] is not None else None)
        if entry['target_png'] != expected_target:
            raise ValueError('Title asset destination differs')
        for key in ('png', 'binary', 'inc'):
            path = assets / entry[key]
            if path.is_symlink() or not path.is_file() or path.parent != assets:
                raise ValueError('Expected regular title input file')
        if (sha(assets / entry['png']) != entry['png_sha256']
                or sha(assets / entry['binary']) != entry['binary_sha256']):
            raise ValueError('Title asset hash differs')
        image = Image.open(assets / entry['png'])
        raw = (assets / entry['binary']).read_bytes()
        if (image.size != (entry['width'], entry['height'])
                or encode_texture(image, entry['format']) != raw
                or inc_bytes(assets / entry['inc']) != raw
                or len(raw) != entry['byte_length']):
            raise ValueError('Title PNG/binary/converter representation differs')
        if entry['target_png'] is None and len(raw) > 4096:
            raise ValueError('Title runtime texture exceeds TMEM')
    if ((assets / 'z_en_mag.c').read_text() != patch_source((source / ACTOR).read_text())
            or sha(assets / 'z_en_mag.c') != manifest['source_patch_sha256']
            or sha(assets / 'ootfa_title_fa_v1.inc') != manifest['runtime_include_sha256']):
        raise ValueError('Title source patch differs')
    return manifest


def verify_object_payload(payload: bytes, original: bytes, assets: Path, expected_sha: str,
                          source: Path) -> dict:
    """Read back the decompressed object_mag DMA file from the final ROM."""
    manifest = validate_assets(source, assets, expected_sha)
    if len(payload) != len(original) or len(payload) != 0x1F440:
        raise ValueError('Unexpected object_mag size')
    reconstructed = bytearray(original)
    records = []
    for entry in manifest['entries']:
        if entry['segment_offset'] is None:
            continue
        offset = int(entry['segment_offset'], 16)
        expected = (assets / entry['binary']).read_bytes()
        if payload[offset:offset + len(expected)] != expected:
            raise ValueError('ROM object_mag texture differs: ' + entry['symbol'])
        reconstructed[offset:offset + len(expected)] = expected
        records.append({'symbol': entry['symbol'], 'segment_offset': entry['segment_offset'],
                        'byte_length': len(expected), 'sha256': entry['binary_sha256']})
    if bytes(reconstructed) != payload:
        raise ValueError('Unrelated object_mag bytes changed')
    return {'object_mag_sha256': hashlib.sha256(payload).hexdigest(),
            'exact_textures': records, 'unrelated_bytes': 'equal to original'}


def verify_overlay_payload(payload: bytes, assets: Path, expected_sha: str, source: Path) -> dict:
    """Read back each aligned native I8 prompt/subtitle from final En_Mag DMA."""
    manifest = validate_assets(source, assets, expected_sha)
    records = []
    for entry in manifest['entries']:
        if entry['segment_offset'] is not None:
            continue
        data = (assets / entry['binary']).read_bytes()
        offset = payload.find(data)
        if offset < 0 or payload.find(data, offset + 1) >= 0 or offset % 8:
            raise ValueError('Expected one aligned runtime title texture: ' + entry['symbol'])
        records.append({'symbol': entry['symbol'], 'overlay_offset': hex(offset),
                        'byte_length': len(data), 'sha256': entry['binary_sha256']})
    return {'exact_runtime_textures': records}


def install(source: Path, assets: Path, expected_sha: str, target: Path) -> dict:
    manifest = validate_assets(source, assets, expected_sha)
    if (not target.resolve().is_relative_to(ROOT / 'private/builds')
            or target.resolve() == source.resolve() or target.name.startswith('restored-')
            or 'oot-v5' in target.name or 'oot-v4' in target.name or 'oot-v3' in target.name):
        raise ValueError('Refusing title install into protected/historical tree')
    if sha(target / ACTOR) != SOURCE_HASHES[str(ACTOR)]:
        raise ValueError('Target En_Mag is not the exact pinned source')
    for entry in manifest['entries']:
        if entry['target_png']:
            destination = target / entry['target_png']
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(assets / entry['png'], destination)
    shutil.copyfile(assets / 'z_en_mag.c', target / ACTOR)
    shutil.copyfile(assets / 'ootfa_title_fa_v1.inc', target / ACTOR.parent / 'ootfa_title_fa_v1.inc')
    return {'installed_source_sha256': sha(target / ACTOR), 'asset_count': len(manifest['entries'])}


def verify(source: Path, assets: Path, expected_sha: str, target: Path) -> dict:
    manifest = validate_assets(source, assets, expected_sha)
    if sha(target / ACTOR) != manifest['source_patch_sha256']:
        raise ValueError('Installed En_Mag source differs')
    if sha(target / ACTOR.parent / 'ootfa_title_fa_v1.inc') != manifest['runtime_include_sha256']:
        raise ValueError('Installed title include differs')
    records = []
    for entry in manifest['entries']:
        if entry['target_png']:
            png = target / entry['target_png']
            inc = target / 'build/ntsc-1.0/assets/objects/object_mag' / entry['inc']
            if sha(png) != entry['png_sha256'] or inc_bytes(inc) != (assets / entry['binary']).read_bytes():
                raise ValueError('Installed stock converter output differs: ' + entry['symbol'])
            records.append({'symbol': entry['symbol'], 'binary_sha256': entry['binary_sha256'],
                            'byte_length': entry['byte_length'], 'segment_offset': entry['segment_offset']})
    return {'format': 'ootfa-title-fa-v1-verify', 'source_patch_sha256': sha(target / ACTOR),
            'converter_assets': records, 'runtime_texture_count': 3,
            'rom_readback': 'unrun by this adapter', 'emulator': 'unrun by this adapter'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('generate', 'install', 'verify'))
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--assets', type=Path)
    parser.add_argument('--manifest-sha256')
    parser.add_argument('--target', type=Path)
    args = parser.parse_args()
    if args.stage == 'generate':
        if args.output is None:
            parser.error('generate requires --output')
        result = generate(args.source, args.output)
        print(json.dumps({'manifest': str(args.output / 'manifest.json'),
                          'manifest_sha256': sha(args.output / 'manifest.json'),
                          'entries': len(result['entries'])}, indent=2))
    else:
        if args.assets is None or args.manifest_sha256 is None or args.target is None:
            parser.error('install/verify require --assets, --manifest-sha256 and --target')
        result = (install if args.stage == 'install' else verify)(
            args.source, args.assets, args.manifest_sha256, args.target)
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
