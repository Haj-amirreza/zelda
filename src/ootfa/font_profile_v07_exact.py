"""Restore v0.7 ordinary glyph pixels/metrics exactly; retain attached marks."""
from pathlib import Path
import hashlib,json
from PIL import ImageFont
from .font import FONT_SHA256, unpack_i4
from .font_profile_v4 import rasterize_cell
from .shaping_v3 import base_glyphs,cluster_glyph_bank

ROOT=Path(__file__).resolve().parents[2]
REFERENCE=ROOT/'private/ootfa-v5-sample-20261101-generated/font-compact'

def compile_font_for_stream(font_path,output,logical_lines,*,max_pixel_size=12,coverage_gamma=1.0):
    if hashlib.sha256(Path(font_path).read_bytes()).hexdigest()!=FONT_SHA256 or max_pixel_size!=12 or coverage_gamma!=1.0:
        raise ValueError('Only exact v0.7 Regular12/no coverage strengthening is allowed')
    original=json.loads((REFERENCE/'font.json').read_text());blob=(REFERENCE/'glyphs.i4').read_bytes()
    if original['pixel_size']!=12 or original['baseline']!=11 or original['font_sha256']!=FONT_SHA256:
        raise ValueError('Original v0.7 font identity differs')
    old={g['character']:g for g in original['glyphs']}
    keys=base_glyphs()|set(map(chr,range(32,127)))
    for line in logical_lines:keys.update(cluster_glyph_bank(line))
    keys=sorted((k for k in keys if len(k)==1),key=ord)+sorted(k for k in keys if len(k)>1)
    face=ImageFont.truetype(str(font_path),12,layout_engine=ImageFont.Layout.BASIC)
    entries=[];cells=[]
    for index,key in enumerate(keys):
        if len(key)==1 and key in old:
            g=dict(old[key]);cell=blob[g['offset']:g['offset']+128];g['texture_shift_y']=0
        else:
            cell,g=rasterize_cell(face,key,11,coverage_gamma=1.0)
        if len(cell)!=128:raise ValueError('Incomplete original cell')
        g.update(index=index,offset=index*128);entries.append(g);cells.append(cell)
    meta={'format':'ootfa-font-authoring-v1','native_rom_ready':False,'policy':'v07-exact-ordinary-with-v3-attached-marks','font_sha256':FONT_SHA256,'pixel_size':12,'baseline':11,'font_weight':400,'weight_profile':'Regular','coverage_gamma':1.0,'glyph_count':len(entries),'glyphs':entries,'cell':[16,16],'texture_format':'I4','reference_font_sha256':hashlib.sha256((REFERENCE/'font.json').read_bytes()).hexdigest(),'reference_atlas_sha256':hashlib.sha256(blob).hexdigest(),'ordinary_pixels_and_metrics_exact':True}
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    (output/'font.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n');(output/'glyphs.i4').write_bytes(b''.join(cells))
    return meta
