"""Split the frozen v1 name atlas into ROM DMA pixels and small resident metadata."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FROZEN = ROOT/'private/name-v1-atlas-20261101-final'
MANIFEST_SHA = 'df5b237c36a2526ac9ed53130f3ef65a31bacf7ad1dbfbc7de301c69e30e60b5'
PIXELS_SHA = '0f10ca2225811cc9375f133b1709f66dee2a8539dddc3838a894b1e09cf49d46'
PREFIX_BYTES = 17792
DMA_OFFSET = PREFIX_BYTES
TEXTURE_BYTES = 24064


def sha(data):
    return hashlib.sha256(data).hexdigest()


def words(data):
    if len(data)%8: raise ValueError('Pixels need64-bit alignment')
    return ','.join(f'0x{int.from_bytes(data[i:i+8],"big"):016X}ULL' for i in range(0,len(data),8))


def generate(output: Path, frozen: Path=FROZEN) -> dict:
    output=output.resolve()
    if not output.is_relative_to((ROOT/'private').resolve()) or output.exists():
        raise ValueError('Use a fresh generated destination under private/')
    payload=(frozen/'atlas.i4').read_bytes(); original=(frozen/'manifest.json').read_bytes()
    if sha(payload)!=PIXELS_SHA or sha(original)!=MANIFEST_SHA:
        raise ValueError('Frozen v1 atlas identity differs')
    manifest=json.loads(original); glyphs=manifest['glyphs']
    if len(glyphs)!=412 or len(payload)!=TEXTURE_BYTES: raise ValueError('Unexpected name atlas geometry')
    metadata=['/* Name v2: metadata only; no resident pixel atlas. */',
              '#define OOTFA_NAME_FONT_DMA_OFFSET 17792',
              '#define OOTFA_NAME_FONT_TEXTURE_COUNT 188',
              'static const unsigned char sOotfaNameAdvance[103][4] = {',
              *['    {'+', '.join(map(str,row))+'},' for row in manifest['advances']],'};',
              'static const unsigned short sOotfaNameGlyphMap[412] = {',
              ','.join(str(g['texture']) for g in glyphs),'};',
              'static const unsigned char sOotfaNameInk[412][4] = {',
              *['    {'+', '.join(map(str,g['ink']))+'},' for g in glyphs],'};',
              'static const unsigned char sOotfaNameOrigin[412] = {',
              ','.join(str(g['origin_x']) for g in glyphs),'};']
    # Exactly one FileChoose translation unit defines the pixels. The other
    # sees the same extern symbol. Main-code message includes metadata only.
    file_data=['#include "metadata.inc"','#ifdef OOTFA_NAME_DEFINE_FILE_ATLAS',
               'const unsigned long long gOotfaNameFileTextures[188][16] = {',
               *['    {'+words(payload[i:i+128])+'},' for i in range(0,len(payload),128)],
               '};','#else','extern const unsigned long long gOotfaNameFileTextures[188][16];','#endif',
               'static const unsigned char* OotfaName_Texture(unsigned short code) {',
               '    if (code >= 412) code = 0;',
               '    return (const unsigned char*)gOotfaNameFileTextures[sOotfaNameGlyphMap[code]];','}']
    old=(frozen/'atlas.inc').read_text()
    for symbol in ('Zwnj','Space'):
        marker=f'static const unsigned long long sOotfaName{symbol}Key[16]'
        start=old.index(marker);end=old.index(';',start)+1
        file_data.append(old[start:end])
    appended=['/* New data only; original139glyph prefix stays byte-exact. */',
              'u64 gOotfaNameFontAtlas[3008] = {',words(payload),'};']
    output.mkdir(parents=True)
    for name,lines in [('metadata.inc',metadata),('file_atlas.inc',file_data),('font_append.inc',appended)]:
        (output/name).write_text('\n'.join(lines)+'\n')
    (output/'atlas.i4').write_bytes(payload)
    report={'schema':'ootfa-persian-name-atlas-v2','source_v1_manifest_sha256':MANIFEST_SHA,
            'atlas_sha256':PIXELS_SHA,'texture_count':188,'texture_bytes':TEXTURE_BYTES,
            'stock_prefix_bytes':PREFIX_BYTES,'new_zero_padding_bytes':0,
            'dma_atlas_offset':DMA_OFFSET,'new_font_bank_bytes':DMA_OFFSET+TEXTURE_BYTES,
            'resident_main_pixel_bytes':0,'file_select_pixel_definitions':1,
            'font_size':12,'baseline':11,'normal_extent_bound':112,'compact_extent_bound':84,
            'files':{p.name:sha(p.read_bytes()) for p in output.iterdir() if p.is_file()}}
    (output/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(generate(args.output),indent=2))
