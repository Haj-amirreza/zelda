#!/usr/bin/env python3
"""Nabooru N64 palette-safe recolor prototype, entirely offline.

No ROM, extracted Nintendo textures, zobj or model is distributed with this source.
Input: user's OWN extracted object_nb.zobj + manifest + original PNGs.
Output: locally modified object, preview PNGs, and optional BPS if ROM repack succeeds.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import struct
import zlib
from PIL import Image, ImageDraw

SOURCE_MD5 = "5bd1fe107bf8106b2ab6650abecd54d6"
DMA_OFFSET = 0x7430
OBJECT_DMA_INDEX = 659
OBJ_SIZE = 0x181E0
PALETTE_CAPACITY = {0x96B0:256, 0xAE70:236, 0xB048:256}
COLOR_PURPLE_DARK=(35,17,55)
COLOR_PURPLE_MID=(100,39,124)
COLOR_PURPLE_LIGHT=(177,99,186)
COLOR_GOLD_DARK=(95,57,23)
COLOR_GOLD_LIGHT=(232,183,93)

def to5(x:int)->int: return max(0,min(31,(int(x)*31+127)//255))
def to5551(c):
    r,g,b,a=c
    return (to5(r)<<11)|(to5(g)<<6)|(to5(b)<<1)|int(a>=128)
def from5551(v):
    return (((v>>11)&31)*255//31,((v>>6)&31)*255//31,((v>>1)&31)*255//31,255 if v&1 else 0)
def lerp(a,b,t):return tuple(round(a[i]*(1-t)+b[i]*t) for i in range(3))
def lum(c):return (0.2126*c[0]+0.7152*c[1]+0.0722*c[2])/255

def color_grade(name:str,c):
    """Distinct N64-era recoloring for red-hair/violet-clothes concept.
    Preserve grayscale cloth shading, eye expressions, skin, and fine jewelry."""
    r,g,b,a=c; L=lum(c)
    if name in {"gNabooruPantsShadedTex","gNabooruPantsUpperTex"}:
        return (*lerp(COLOR_PURPLE_DARK,COLOR_PURPLE_LIGHT, min(1,0.13+L*.86)),a)
    if name=="gNabooruPantsLowerTex":
        if (g>r*1.05 and b>r*.85) or (b>r*1.2):
            return (*lerp(COLOR_GOLD_DARK,COLOR_GOLD_LIGHT,L),a)
        return (*lerp(COLOR_PURPLE_DARK,COLOR_PURPLE_LIGHT, L),a)
    if name=="gNabooruTopClothTex":
        if g>r*1.18 and b>r*.82:
            return (*lerp(COLOR_GOLD_DARK,COLOR_GOLD_LIGHT,L),a)
        return (*lerp(COLOR_PURPLE_DARK,COLOR_PURPLE_LIGHT, L),a)
    if name in {"gNabooruGloveForearmTex","gNabooruGloveHandTopTex","gNabooruGloveHandPalmTex"}:
        gray=0.62+L*.34
        return (round(247*gray),round(229*gray),round(211*gray),a)
    if name in {"gNabooruShoeSideTex","gNabooruShoeTopTex"}:
        if r>g*1.25 and r>b*1.25:
            return (*lerp((68,17,35),(185,47,66),L),a)
        return c
    if name=="gNabooruHairTex":
        if r>g*1.12 and r>b*1.2:
            return (min(255,round(r*1.03)),round(g*.79),round(b*.82),a)
    if name=="gNabooruLipsTex":
        return (*lerp((65,18,46),(170,73,113),L),a)
    return c

def encode_texture_rgba16(pixels):
    return b''.join(struct.pack('>H',to5551(c)) for c in pixels)

def recolor(zobj:bytes,manifest:dict,orig_dir:Path,output:Path):
    if len(zobj)!=OBJ_SIZE:raise ValueError('Unexpected object_nb size')
    if hashlib.sha256(zobj).hexdigest()!=manifest['object_sha256']:
        raise ValueError('Original object hash does not match manifest')
    output.mkdir(parents=True,exist_ok=True)
    new = bytearray(zobj)
    groups=defaultdict(list); report=[]
    changed=[]
    for tex in manifest['textures']:
        name=tex['name']
        if name.endswith('TLUT'):continue
        im=Image.open(orig_dir/tex['file']).convert('RGBA')
        if im.size != (tex['width'],tex['height']):raise ValueError(f'wrong PNG size for {name}')
        original=list(im.getdata())
        target=[color_grade(name,c) for c in original]
        target=[from5551(to5551(c)) for c in target]
        if target!=[from5551(to5551(c)) for c in original]:changed.append(name)
        rec={'tex':tex,'original':original,'target':target}
        if tex['format']=='ci8':
            groups[int(tex['tlut_offset'],16)].append(rec)
        elif tex['format']=='rgba16':
            off=int(tex['offset'],16)
            new[off:off+len(target)*2]=encode_texture_rgba16(target)
        else:raise ValueError(f"unsupported texture format {tex['format']}")
        if name in changed:
            o=Image.new('RGBA',im.size);o.putdata(target);o.save(output/(name+'.png'))
    for paloff,records in groups.items():
        cap=PALETTE_CAPACITY[paloff]
        histogram=Counter(to5551(px) for rec in records for px in rec['target'])
        palette=[v for v,_ in histogram.most_common(cap)]
        while len(palette)<cap:palette.append(0x0001)
        palette_rgb=[from5551(x) for x in palette]
        mapping={}
        def nearest(c):
            key=to5551(c)
            if key in mapping:return mapping[key]
            if key in index:idx=index[key]
            else:
                rr,gg,bb,aa=from5551(key)
                idx=min(range(len(palette_rgb)),key=lambda j:
                    (palette_rgb[j][0]-rr)**2+(palette_rgb[j][1]-gg)**2+(palette_rgb[j][2]-bb)**2+4*(palette_rgb[j][3]-aa)**2)
            mapping[key]=idx
            return idx
        index={key:i for i,key in enumerate(palette)}
        new[paloff:paloff+cap*2]=b''.join(struct.pack('>H',p) for p in palette)
        for rec in records:
            tex=rec['tex'];off=int(tex['offset'],16)
            data=bytes(nearest(c) for c in rec['target'])
            new[off:off+len(data)]=data
            reconstructed=[palette_rgb[i] for i in data]
            if tex['name'] in changed:
                out=Image.new('RGBA',(tex['width'],tex['height']))
                out.putdata(reconstructed)
                out.save(output/(tex['name']+'.png'))
            diffs=[max(abs(a[i]-b[i]) for i in range(3)) for a,b in zip(rec['target'],reconstructed)]
            report.append({'texture':tex['name'],'palette_offset':hex(paloff),'mean_max_channel_error':round(sum(diffs)/len(diffs),3),'peak_error':max(diffs)})
    return bytes(new),changed,report

def make_sheet(texdir:Path, names:list[str], out:Path):
    sel=[texdir/(n+'.png') for n in names if (texdir/(n+'.png')).exists()]
    if not sel:return
    cols=4;tilew=180;tileh=158
    sheet=Image.new('RGB',(tilew*cols,tileh*math.ceil(len(sel)/cols)),(249,248,251));draw=ImageDraw.Draw(sheet)
    for i,p in enumerate(sel):
        im=Image.open(p).convert('RGBA');im=im.resize((min(120,im.width*6),min(120,im.height*6)),Image.Resampling.NEAREST)
        x=(i%cols)*tilew;y=(i//cols)*tileh
        sheet.paste(im,(x+int((tilew-im.width)/2),y+3),im)
        draw.text((x+7,y+129),p.stem.replace('gNabooru','')[:25],fill=(39,25,50))
    sheet.save(out)

def yaz0_decompress(data:bytes):
    if data[:4]!=b'Yaz0':raise ValueError('Not Yaz0')
    length=int.from_bytes(data[4:8],'big');out=bytearray();pos=16;code=0;left=0
    while len(out)<length:
        if not left:code=data[pos];pos+=1;left=8
        if code & 0x80:out.append(data[pos]);pos+=1
        else:
            b1,b2=data[pos:pos+2];pos+=2;d=((b1&15)<<8)|b2;count=b1>>4
            if count==0:count=data[pos]+18;pos+=1
            else:count+=2
            j=len(out)-d-1
            if j<0:raise ValueError('invalid backreference')
            for _ in range(count):out.append(out[j]);j+=1
        code=(code<<1)&255;left-=1
    if len(out)!=length:raise ValueError('Yaz0 decoded length mismatch')
    return bytes(out)

def yaz0_compress(data:bytes):
    """LZ77 Yaz0 encoder with 3-byte rolling dictionary and bounded candidates."""
    from collections import deque
    where=defaultdict(deque);n=len(data)
    def register(i):
        if i+2>=n:return
        key=data[i:i+3];dq=where[key]
        while dq and i-dq[0]>4096:dq.popleft()
        dq.append(i)
        if len(dq)>72:dq.popleft()
    def best(i):
        if i+2>=n:return (0,0)
        dq=where.get(data[i:i+3]);length=0;dist=0
        if dq:
            for start in reversed(dq):
                if i-start>4096:break
                l=3;limit=min(273,n-i)
                while l<limit and data[start+l]==data[i+l]:l+=1
                if l>length:length=l;dist=i-start-1
                if l>=273:break
        return length,dist
    output=bytearray(b'Yaz0'+len(data).to_bytes(4,'big')+b'\0'*8)
    i=0
    while i<n:
        flags=0;block=bytearray()
        for bit in range(8):
            if i>=n:break
            length,dist=best(i)
            if length>=3:
                if length>=18:block.extend(((dist>>8)&15,dist&255,length-18))
                else:block.extend((((length-2)<<4)|((dist>>8)&15),dist&255))
                for j in range(i,i+length):register(j)
                i+=length
            else:
                flags|=0x80>>bit
                block.append(data[i]);register(i);i+=1
        output.append(flags);output.extend(block)
    return bytes(output)

def n64_crc(rom:bytes):
    """IPL3 CIC-6105 checksum, 0x1000..0x101000, for OoT NTSC v1.0."""
    seed=0xDF26F436
    t1=t2=t3=t4=t5=t6=seed
    for i in range(0x1000,0x101000,4):
        d=int.from_bytes(rom[i:i+4],'big');x=(t6+d)&0xffffffff
        if x<t6:t4=(t4+1)&0xffffffff
        t6=x;t3^=d
        r=((d << (d&31)) | (d >> (32-(d&31)))) & 0xffffffff if d&31 else d
        t5=(t5+r)&0xffffffff
        if t2>d:t2^=r
        else:t2^=t6^d
        extra=int.from_bytes(rom[0x750+(i&0xff):0x754+(i&0xff)],'big')
        t1=(t1 + (extra^d))&0xffffffff
    return (t6^t4^t3)&0xffffffff,(t5^t2^t1)&0xffffffff

def bps_varint(number:int)->bytes:
    o=bytearray()
    while True:
        part=number&0x7f;number>>=7
        if number==0:o.append(part|0x80);break
        o.append(part);number-=1
    return bytes(o)

def make_bps(source:bytes,target:bytes)->bytes:
    """BPS with SourceRead and TargetRead; small for one-object ROM edits."""
    p=bytearray(b'BPS1'+bps_varint(len(source))+bps_varint(len(target))+bps_varint(0));i=0;n=len(target)
    while i<n:
        equal=i<len(source) and source[i]==target[i]
        j=i+1
        if equal:
            while j<n and j<len(source) and source[j]==target[j]:j+=1
            p.extend(bps_varint(((j-i-1)<<2)|0))
        else:
            while j<n and (j>=len(source) or source[j]!=target[j]):j+=1
            p.extend(bps_varint(((j-i-1)<<2)|1));p.extend(target[i:j])
        i=j
    p.extend(struct.pack('<II',zlib.crc32(source),zlib.crc32(target)))
    p.extend(struct.pack('<I',zlib.crc32(p)))
    return bytes(p)

def dma_info(rom:bytes):
    entry=struct.unpack_from('>IIII',rom,DMA_OFFSET+OBJECT_DMA_INDEX*16)
    return dict(zip(['vrom_start','vrom_end','rom_start','rom_end'],entry))

def repack_rom(rom:bytes,edited_zobj:bytes):
    entry=dma_info(rom)
    expected=(0x1492000,0x14AA1E0,0x1047600,0x1057590)
    actual=tuple(entry.values())
    if actual!=expected:raise ValueError(f'Unexpected Nabooru DMA: {actual!r}')
    old_compressed=rom[entry['rom_start']:entry['rom_end']]
    if len(edited_zobj)!=OBJ_SIZE:
        raise ValueError('Object length mismatch')
    if len(yaz0_decompress(old_compressed))!=OBJ_SIZE:
        raise ValueError('Unexpected original Yaz0 decoded size')
    compressed=yaz0_compress(edited_zobj)
    if yaz0_decompress(compressed)!=edited_zobj:raise AssertionError('Yaz0 round-trip failed')
    limit=len(old_compressed)
    if len(compressed)>limit:
        raise ValueError(f'Yaz0 output {len(compressed):,} bytes exceeds original {limit:,}; safe in-place patch refused')
    new=bytearray(rom)
    new[entry['rom_start']:entry['rom_end']]=compressed+b'\0'*(limit-len(compressed))
    crc1,crc2=n64_crc(new)
    struct.pack_into('>II',new,0x10,crc1,crc2)
    return bytes(new),dict(compressed_new=len(compressed),compressed_original=limit,crc1=f'{crc1:08X}',crc2=f'{crc2:08X}')

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--input',type=Path,required=True,help='extracted/ folder containing manifest and model/object_nb.zobj')
    a.add_argument('--out',type=Path,required=True)
    a.add_argument('--rom',type=Path,help='Optional original NTSC US 1.0 .z64 for BPS patch')
    a.add_argument('--keep-rom',action='store_true',help='Explicitly save modified ROM locally; never add to GitHub')
    args=a.parse_args()
    manifest=json.loads((args.input/'manifest.json').read_text())
    original=(args.input/'model/object_nb.zobj').read_bytes()
    args.out.mkdir(parents=True,exist_ok=True)
    edited,changed,error=recolor(original,manifest,args.input,args.out/'textures')
    (args.out/'object_nb_modified.zobj').write_bytes(edited)
    make_sheet(args.out/'textures',changed,args.out/'preview.png')
    report={'source_md5':SOURCE_MD5,'changed_textures':changed,'recolor_error':error,'object_sha256':hashlib.sha256(edited).hexdigest(),'bps_created':False}
    if args.rom:
        rom=args.rom.read_bytes()
        if hashlib.md5(rom).hexdigest()!=SOURCE_MD5:raise ValueError('Wrong ROM checksum; refusing to patch')
        patched,stats=repack_rom(rom,edited)
        bps=make_bps(rom,patched)
        (args.out/'nabooru_violet_ntsc10.bps').write_bytes(bps)
        report['bps_created']=True;report['rom_patch']=stats;report['bps_bytes']=len(bps)
        if args.keep_rom:(args.out/'local_modified_rom.z64').write_bytes(patched)
    (args.out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='recolor_error'},indent=2))

if __name__=='__main__':main()
