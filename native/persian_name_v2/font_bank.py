"""Append exact name pixels to the pinned uncompressed NES font ROM segment."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import shutil
from ootfa.rom import FONT_DMA_INDEX,extract_dma_file,read_dma_table

ROOT=Path(__file__).resolve().parents[2]
FONT_SOURCE=Path('extracted/ntsc-1.0/assets/textures/nes_font_static/nes_font_static.c')
SOURCE_SHA='3999cad36ca0116c96b8211d96f06709349abbd9e1a00bc12b2818b58fbd5bdd'
PREFIX_SHA='2b84863bec464eafae7220c663d9f9897503e173f79ed1090ff89147670e88b5'
BASE_SHA='c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506'
ATLAS_SHA='0f10ca2225811cc9375f133b1709f66dee2a8539dddc3838a894b1e09cf49d46'
PREFIX_BYTES=17792
ATLAS_BYTES=24064
FONT_BYTES=PREFIX_BYTES+ATLAS_BYTES


def sha(data):return hashlib.sha256(data).hexdigest()


def checked(path,expected):
    if path.is_symlink() or not path.is_file() or sha(path.read_bytes())!=expected:
        raise ValueError('Pinned font input differs: '+str(path))
    return path.read_bytes()


def validate(source_tree:Path,generated:Path):
    original=checked(source_tree/FONT_SOURCE,SOURCE_SHA)
    base=checked(ROOT/'private/base-us-10.z64',BASE_SHA)
    entry=read_dma_table(base)[FONT_DMA_INDEX]
    prefix=extract_dma_file(base,entry)
    if entry.rom_end!=0 or len(prefix)!=PREFIX_BYTES or sha(prefix)!=PREFIX_SHA:
        raise ValueError('Expected original uncompressed139-cell font segment')
    atlas=checked(generated/'atlas.i4',ATLAS_SHA)
    manifest=json.loads((generated/'manifest.json').read_text())
    if (manifest.get('schema'),manifest.get('stock_prefix_bytes'),manifest.get('dma_atlas_offset'),
        manifest.get('new_zero_padding_bytes'),manifest.get('texture_bytes'),manifest.get('new_font_bank_bytes')) != (
        'ootfa-persian-name-atlas-v2',PREFIX_BYTES,PREFIX_BYTES,0,ATLAS_BYTES,FONT_BYTES):
        raise ValueError('Wrong v2 font append offset/length contract')
    appendix=(generated/'font_append.inc').read_bytes()
    if sha(appendix)!=manifest['files']['font_append.inc']:
        raise ValueError('Generated font appendix differs')
    spec=(source_tree/'spec/spec').read_text()
    start=spec.index('    name "nes_font_static"')
    block=spec[start:spec.index('endseg',start)]
    if ('compress' in block or 'number 10' not in block or
        'assets/textures/nes_font_static/nes_font_static.o' not in block):
        raise ValueError('Pinned NES font spec segment differs')
    return original,prefix,atlas,appendix,entry


def generate(source_tree:Path,generated:Path,output:Path)->dict:
    output=output.resolve()
    if output.exists() or not output.is_relative_to((ROOT/'private').resolve()):
        raise ValueError('Font source generation needs a fresh private destination')
    original,prefix,atlas,appendix,entry=validate(source_tree,generated)
    modified=original+b'\n/* Ootfa name v2: ROM-only glyph tail; original prefix unchanged. */\n#include "ootfa_name_font_append.inc"\n'
    output.mkdir(parents=True)
    (output/'nes_font_static.c').write_bytes(modified)
    (output/'ootfa_name_font_append.inc').write_bytes(appendix)
    (output/'expected-font-bank.bin').write_bytes(prefix+atlas)
    report={'schema':'ootfa-name-v2-font-bank-v1','source_relative':str(FONT_SOURCE),
            'pristine_source_sha256':SOURCE_SHA,'patched_source_sha256':sha(modified),
            'appendix_sha256':sha(appendix),'font_dma_index':FONT_DMA_INDEX,
            'original_font_uncompressed':entry.rom_end==0,'required_final_font_uncompressed':True,
            'stock_prefix_bytes':PREFIX_BYTES,'stock_prefix_sha256':PREFIX_SHA,
            'new_zero_padding_bytes':0,'atlas_offset':PREFIX_BYTES,'atlas_bytes':ATLAS_BYTES,
            'atlas_sha256':ATLAS_SHA,'expected_bank_bytes':FONT_BYTES,'expected_bank_sha256':sha(prefix+atlas),
            'stock_prefix_preserved':True,'spec_changed':False}
    (output/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def install(source_tree:Path,target_tree:Path,generated:Path,output:Path)->dict:
    source_tree,target_tree=source_tree.resolve(),target_tree.resolve()
    if (source_tree==target_tree or not target_tree.is_relative_to((ROOT/'private/builds').resolve()) or
        not target_tree.name.startswith('oot-v6a2') or target_tree/FONT_SOURCE==(source_tree/FONT_SOURCE)):
        raise ValueError('Font installation requires an independent private oot-v6a2 build')
    checked(target_tree/FONT_SOURCE,SOURCE_SHA)
    if (target_tree/FONT_SOURCE).samefile(source_tree/FONT_SOURCE):
        raise ValueError('Font source and target must not share an inode')
    destination=target_tree/FONT_SOURCE.parent/'ootfa_name_font_append.inc'
    if destination.exists() or destination.is_symlink():raise ValueError('Font appendix already exists')
    report=generate(source_tree,generated,output)
    shutil.copyfile(output/'nes_font_static.c',target_tree/FONT_SOURCE)
    shutil.copyfile(output/'ootfa_name_font_append.inc',destination)
    return report


def verify_rom(rom:bytes,generated:Path)->dict:
    atlas=checked(generated/'atlas.i4',ATLAS_SHA)
    entry=read_dma_table(rom)[FONT_DMA_INDEX]
    if entry.rom_end!=0:raise ValueError('Lazy-DMA NES font bank became compressed')
    actual=extract_dma_file(rom,entry)
    if len(actual)!=FONT_BYTES or sha(actual[:PREFIX_BYTES])!=PREFIX_SHA or actual[PREFIX_BYTES:]!=atlas:
        raise ValueError('Final ROM font prefix/offset/pixels differ')
    return {'font_dma_index':FONT_DMA_INDEX,'uncompressed':True,'bytes':len(actual),
            'stock_prefix_bytes':PREFIX_BYTES,'stock_prefix_sha256':PREFIX_SHA,
            'atlas_offset':PREFIX_BYTES,'atlas_sha256':ATLAS_SHA,'bank_sha256':sha(actual),
            'all188_dma_cells_byte_exact':all(actual[PREFIX_BYTES+i*128:PREFIX_BYTES+(i+1)*128]==atlas[i*128:(i+1)*128] for i in range(188))}
