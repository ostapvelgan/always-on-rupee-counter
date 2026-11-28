"""Dependency-free static checks for v1.0 wallet-test ZIPs and existing suite mods."""
from pathlib import Path
from build_wallet_v1 import patch_ranges, checked_file
from pack_test import release_info
import zipfile, io, struct, hashlib, json
OUT=Path(__file__).parent/'release'

def intersect(a,b):return any(x < y2 and x2 > y for x,x2 in a for y,y2 in b)

def info(blob):
    off,_,sz,_=struct.unpack_from('<4I',blob,0x10)
    return blob[off:off+sz]

def test():
    variants=[]
    for s,name in [(0,'Current Only'),(1,'Current & Max')]:
        p=OUT/f'Always-On Rupee Counter v1.0 - {name} - WALLET TEST.zip'
        with zipfile.ZipFile(p) as z:
            assert len(z.namelist())==3
            assert z.testzip() is None
            nso=checked_file(z,'subsdk7')
            ips=checked_file(z,'.ips')
            readme=checked_file(z,'README.txt')
            assert b'GREEN' in readme and b'BLUE' in readme and b'RED' in readme
        old_nso, old_ips=release_info(s)
        assert ips==old_ips
        text=info(nso)
        assert len(text)<4096 and text[:4] == old_nso[0x100:0x104]
        assert b'Obj_Rupee_Green\x00' in text and b'Obj_Rupee_Blue\x00' in text and b'Obj_Rupee_Red\x00' in text
        assert b'wallet max=\x00' in text
        for i in range(3):
            o,_,n,_=struct.unpack_from('<4I',nso,0x10+i*16)
            segment=nso[o:o+n]
            assert hashlib.sha256(segment).digest()==nso[0xA0+i*32:0xC0+i*32]
        variants.append(text)
        print('VALID',name,'IPS exactly preserved, NSO hashes valid, text',len(text),'bytes')
    diff=[k for k in range(len(variants[0])) if variants[0][k]!=variants[1][k]]
    assert len(diff)==1
    print('VALID', 'variant differences',diff)
    dist=Path('/mnt/data/dist(4).zip')
    examined=[]
    if dist.exists():
     with zipfile.ZipFile(dist) as suite:
        for name in suite.namelist():
            if not name.endswith('.zip') or name.startswith('Always-On'):continue
            with zipfile.ZipFile(io.BytesIO(suite.read(name))) as mod:
                ips_files=[n for n in mod.namelist() if n.endswith('.ips')]
                for f in ips_files:
                    a=patch_ranges(ips)
                    b=patch_ranges(mod.read(f))
                    assert not intersect(a,b), 'Collision with '+name
                    examined.append(name)
    print('VALID no IPS overlap with',len(examined),'Time/Edge suite release packages')
    # all ultrawide variants in fixtures
    fixture=Path(__file__).parent/'Hyrule HUD Suite/tests/fixtures/ultrawide'
    count=0
    for f in fixture.rglob('*'):
        if f.suffix.lower()=='.ips':
            patches=[f.read_bytes()]
        elif f.suffix.lower()=='.zip':
            with zipfile.ZipFile(f) as z:
                patches=[z.read(n) for n in z.namelist() if n.endswith('.ips')]
        else:continue
        for candidate in patches:
            if candidate.startswith(b'IPS32'):
                assert not intersect(patch_ranges(ips),patch_ranges(candidate)), 'Overlap '+str(f)
                count+=1
    print('VALID no IPS overlap with',count,'archived Ultrawide IPS variants')
    print('PASS static checks')
if __name__=='__main__':test()
