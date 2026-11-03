from __future__ import annotations
import importlib.util
import struct
import unittest
import zlib
from pathlib import Path

BUILD=Path(__file__).resolve().parents[1]/'build.py'
spec=importlib.util.spec_from_file_location('nabooru_violet_build',BUILD)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def unvar(data,pos):
    result=0;shift=1
    while True:
        b=data[pos];pos+=1
        result+=(b&0x7f)*shift
        if b&0x80:return result,pos
        shift<<=7;result+=shift

def apply_bps(src,patch):
    assert patch[:4]==b'BPS1'
    p=4
    ss,p=unvar(patch,p);tt,p=unvar(patch,p);metadata,p=unvar(patch,p)
    assert ss==len(src)
    p+=metadata;out=bytearray()
    while len(out)<tt:
        instr,p=unvar(patch,p);kind=instr&3;length=(instr>>2)+1
        if kind==0:out.extend(src[len(out):len(out)+length])
        elif kind==1:out.extend(patch[p:p+length]);p+=length
        else:raise AssertionError('Unexpected BPS copy command')
    assert len(out)==tt
    source_crc,target_crc,patch_crc=struct.unpack_from('<III',patch,p)
    assert zlib.crc32(src)==source_crc
    assert zlib.crc32(out)==target_crc
    assert zlib.crc32(patch[:-4])==patch_crc
    return bytes(out)

class TestNabooruBuilder(unittest.TestCase):
    def test_rgba16_roundtrip(self):
        for x in [(255,0,0,255),(100,30,200,255),(0,0,0,0),(255,255,255,255)]:
            a=mod.from5551(mod.to5551(x))
            assert all(abs(a[i]-x[i])<=8 for i in range(3))
    def test_yaz0_roundtrip(self):
        for sample in [b'',b'A'*1000,bytes(range(256))*2,bytes(range(37))*47]:
            self.assertEqual(mod.yaz0_decompress(mod.yaz0_compress(sample)),sample)
    def test_bps_roundtrip(self):
        source=b'ABCDEFGHIJKLOP'*13
        target=b'ABCDEFGHIJnoKLOP'*12+b'AAAAAAAAAB'
        self.assertEqual(apply_bps(source,mod.make_bps(source,target)),target)

if __name__=='__main__':unittest.main()
