"""Native-size contextual glyph rasterization through HarfBuzz and FreeType.

Logical-context shaping avoids empty legacy presentation aliases in modern fonts.
This is an offline font tool; N64 wire, texture cells and runtime stay unchanged.
"""
import ctypes as C
import ctypes.util
from pathlib import Path
from PIL import Image, ImageChops
import freetype
from arabic_reshaper.letters import LETTERS_ARABIC
from .shaping_v3 import _forms_for, normalize_persian, validate_glyph_key


class Info(C.Structure):
    _fields_ = [(n,C.c_uint32) for n in ('codepoint','mask','cluster','var1','var2')]


class Position(C.Structure):
    _fields_ = [(n,C.c_int32) for n in ('x_advance','y_advance','x_offset','y_offset','var')]


class Feature(C.Structure):
    _fields_ = [(n,C.c_uint32) for n in ('tag','value','start','end')]


CONTEXT = {}
for base in LETTERS_ARABIC:
    if normalize_persian(base) != base:
        continue
    for form, char in enumerate(_forms_for(base)):
        if char:
            CONTEXT.setdefault(char,(base,form))


class GlyphRaster:
    def __init__(self,path,pixels):
        if type(pixels) is not int or not 8 <= pixels <= 32:
            raise ValueError('Choose an explicit native comparison size in8..32px')
        self.path,self.pixels=Path(path),pixels
        self.face=freetype.Face(str(path));self.face.set_pixel_sizes(0,pixels)
        library=ctypes.util.find_library('harfbuzz')
        if library is None:raise ValueError('Native HarfBuzz is required')
        h=self.hb=C.CDLL(library)
        defs={
            'hb_blob_create_from_file_or_fail':(C.c_void_p,[C.c_char_p]),
            'hb_face_create':(C.c_void_p,[C.c_void_p,C.c_uint]),
            'hb_font_create':(C.c_void_p,[C.c_void_p]),
            'hb_ot_font_set_funcs':(None,[C.c_void_p]),
            'hb_font_set_scale':(None,[C.c_void_p,C.c_int,C.c_int]),
            'hb_buffer_create':(C.c_void_p,[]),
            'hb_buffer_add_codepoints':(None,[C.c_void_p,C.POINTER(C.c_uint32),C.c_int,C.c_uint,C.c_int]),
            'hb_buffer_guess_segment_properties':(None,[C.c_void_p]),
            'hb_language_from_string':(C.c_void_p,[C.c_char_p,C.c_int]),
            'hb_buffer_set_language':(None,[C.c_void_p,C.c_void_p]),
            'hb_feature_from_string':(C.c_int,[C.c_char_p,C.c_int,C.POINTER(Feature)]),
            'hb_shape':(None,[C.c_void_p,C.c_void_p,C.POINTER(Feature),C.c_uint]),
            'hb_buffer_get_glyph_infos':(C.POINTER(Info),[C.c_void_p,C.POINTER(C.c_uint)]),
            'hb_buffer_get_glyph_positions':(C.POINTER(Position),[C.c_void_p,C.POINTER(C.c_uint)]),
            'hb_buffer_destroy':(None,[C.c_void_p]),'hb_font_destroy':(None,[C.c_void_p]),
            'hb_face_destroy':(None,[C.c_void_p]),'hb_blob_destroy':(None,[C.c_void_p])}
        for name,(restype,args) in defs.items():
            f=getattr(h,name);f.restype=restype;f.argtypes=args
        self.blob=h.hb_blob_create_from_file_or_fail(str(path).encode())
        if not self.blob:raise ValueError('Font cannot be loaded')
        self.hface=h.hb_face_create(self.blob,0);self.font=h.hb_font_create(self.hface)
        h.hb_ot_font_set_funcs(self.font);h.hb_font_set_scale(self.font,pixels*64,pixels*64)
        # Atlas entries are reusable contextual forms. Pair-dependent kerning
        # would make their advances differ with the representative neighbors.
        self.features=(Feature*5)()
        for dest,feature in zip(self.features,(b'liga=0',b'rlig=0',b'calt=0',b'clig=0',b'kern=0')):
            if not h.hb_feature_from_string(feature,-1,C.byref(dest)):raise ValueError('Invalid shaping feature')

    def close(self):
        if self.font:
            self.hb.hb_font_destroy(self.font);self.hb.hb_face_destroy(self.hface);self.hb.hb_blob_destroy(self.blob)
            self.font=self.hface=self.blob=None

    def glyph(self,key):
        validate_glyph_key(key)
        base,form=CONTEXT.get(key[0],(key[0],0))
        before='ب' if form in (2,3) else '';after='ب' if form in (1,2) else ''
        text=before+base+key[1:]+after;target=len(before)
        h=self.hb;buf=h.hb_buffer_create()
        try:
            points=(C.c_uint32*len(text))(*map(ord,text))
            h.hb_buffer_add_codepoints(buf,points,len(text),0,len(text));h.hb_buffer_guess_segment_properties(buf)
            h.hb_buffer_set_language(buf,h.hb_language_from_string(b'fa',-1));h.hb_shape(self.font,buf,self.features,len(self.features))
            count=C.c_uint();infos=h.hb_buffer_get_glyph_infos(buf,C.byref(count));positions=h.hb_buffer_get_glyph_positions(buf,C.byref(count))
            group=[];pen=0
            for i in range(count.value):
                p=positions[i]
                if infos[i].cluster==target:group.append((infos[i].codepoint,pen+p.x_offset,p.y_offset,p.x_advance))
                pen+=p.x_advance
            if not group or any(g[0]==0 for g in group):raise ValueError('missing-logical-glyph')
            # A mark may have negative attachment offset; align the cluster's
            # pen, not its leftmost mark, to preserve its true horizontal bearing.
            group_pen=[];pen=0
            for i in range(count.value):
                if infos[i].cluster==target:group_pen.append(pen)
                pen+=positions[i].x_advance
            origin=min(group_pen)
            guard=Image.new('L',(96,96));glyph_ids=[]
            for gid,x,y,advance in group:
                self.face.load_glyph(gid,freetype.FT_LOAD_RENDER|freetype.FT_LOAD_TARGET_NORMAL)
                slot=self.face.glyph;bitmap=slot.bitmap;glyph_ids.append(gid)
                if not bitmap.width or not bitmap.rows:continue
                if bitmap.pixel_mode!=freetype.FT_PIXEL_MODE_GRAY:raise ValueError('Non-gray font raster')
                im=Image.frombytes('L',(abs(bitmap.pitch),bitmap.rows),bytes(bitmap.buffer)).crop((0,0,bitmap.width,bitmap.rows))
                left=40+round((x-origin)/64)+slot.bitmap_left;top=40-round(y/64)-slot.bitmap_top
                layer=Image.new('L',guard.size);layer.paste(im,(left,top));guard=ImageChops.lighter(guard,layer)
            bounds=guard.getbbox()
            if bounds is None:
                if not key.isspace():raise ValueError('empty-visible-glyph')
                box=(0,0,0,0)
            else:box=tuple(v-40 for v in bounds)
            advance=max(0,round(sum(g[3] for g in group)/64))
            return guard,box,advance,glyph_ids
        finally:h.hb_buffer_destroy(buf)
