from pathlib import Path
from struct import unpack_from
import json,os,sys,zipfile,subprocess
ROOT=Path(__file__).parent/'Hyrule HUD Suite'
registry=json.loads((ROOT/'registry/memory_registry.json').read_text())
exec((ROOT/'src/shared/notify_geometry.py').read_text(), nd:={})

def parse_ips32(b):
 p=5; r={}; assert b[:5]==b'IPS32'
 while b[p:p+4]!=b'EEOF':
  a=int.from_bytes(b[p:p+4],'big')-0x100;n=int.from_bytes(b[p+4:p+6],'big');p+=6
  r[a]=b[p:p+n];p+=n
 return r

def equs(show_max, ips):
 lines=[f'.equ DATA_PAGE, 0x2000',f'.equ RUPEE_SHOW_MAX, {show_max}','.equ NOTIFY_MODULE, 2']
 def split(name,v):
  lines.extend((f'.equ {name}, {v:#x}',f'.equ {name}_LO, {v&65535:#x}',f'.equ {name}_HI, {v>>16:#x}'))
 mod=registry['mods']['rupee']
 for h in mod['hooks']:
  name=f'HOOK_RUPEE_{h["id"].upper()}'; at=int(h['address'],16)
  split(name,at)
  split('SIG_RUPEE_'+h['id'].upper(),unpack_from('<I',ips[at])[0])
 for id in list(mod['slots'])+mod['reads']:
  owner=next(m for m in registry['mods'].values() if id in m['slots'])
  split('SLOT_'+id.upper(),int(owner['slots'][id]['address'],16))
 game=registry['game']
 split('MAIN_MOD0',int(game['mod0_offset'],16))
 split('MAIN_TEXT_SPAN',int(game['segments']['rodata']['start'],16))
 split('PAD_START',int(game['executable_padding']['start'],16))
 split('PAD_END',int(game['executable_padding']['end'],16))
 return '\n'.join(lines)+'\n'+nd['equates']()

def compile_variant(show_max,out):
 label='Current Only' if show_max==0 else 'Current & Max'
 file_name=f'Always-On Rupee Counter v0.9 - {label}.zip'
 candidates=[ROOT/'dist'/file_name,Path(__file__).parent/file_name,Path(os.environ.get('HHS_RUPEE_V09_DIR','.'))/file_name]
 srczip=next((p for p in candidates if p.exists()),None)
 if srczip is None:raise FileNotFoundError(f'Provide the original {file_name} beside build_clang.py or in Hyrule HUD Suite/dist/')
 with zipfile.ZipFile(srczip) as z:
  ip=z.read(next(n for n in z.namelist() if n.endswith('.ips')))
 ips=parse_ips32(ip)
 raw=equs(show_max,ips)
 for f in ['src/common/module.s','src/rupee/rupee.s','src/shared/notify_relocate.s']:
  raw+='\n'+(ROOT/f).read_text()+'\n'
 out=Path(out);out.parent.mkdir(exist_ok=True,parents=True)
 (out.with_suffix('.s')).write_text(raw)
 # [PixelSage staging] toolchain from HHS_LLVM_MINGW (llvm-mingw root) or PATH; was a machine-specific /usr/local/swift path
 _b=Path(os.environ['HHS_LLVM_MINGW'])/'bin' if os.environ.get('HHS_LLVM_MINGW') else None
 _t=lambda n:str(_b/(n+'.exe')) if _b and (_b/(n+'.exe')).exists() else (str(_b/n) if _b else n)
 clang=_t('clang');lld=_t('ld.lld');objcopy=_t('llvm-objcopy')
 subprocess.run([clang,'-target','aarch64-linux-gnu','-c',str(out.with_suffix('.s')),'-o',str(out.with_suffix('.o'))],check=True)
 subprocess.run([lld,'-m','aarch64elf','-Ttext=0','--image-base=0','-e','0','--build-id=none','-o',str(out.with_suffix('.elf')),str(out.with_suffix('.o'))],check=True)
 subprocess.run([objcopy,'-O','binary',str(out.with_suffix('.elf')),str(out)],check=True)
 return out.read_bytes()

if __name__=='__main__':
 for s in [0,1]:
  text=compile_variant(s,Path(__file__).parent/f'original_{s}.bin')
  z=zipfile.ZipFile(f'/mnt/data/Always-On Rupee Counter v0.9 - {"Current & Max" if s else "Current Only"}.zip')
  n=next(n for n in z.namelist() if n.endswith('subsdk7'))
  blob=z.read(n);offset,_,size,_=unpack_from('<4I',blob,0x10)
  before=blob[offset:offset+size]
  mismatches=[i for i in range(min(len(text),len(before))) if text[i]!=before[i]]
  print('variant',s,'compiled',len(text),'original',len(before),'diff',len(mismatches),mismatches[:30]);print('orig:', before[:24].hex(),'clang:',text[:24].hex())
