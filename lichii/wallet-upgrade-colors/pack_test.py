from pathlib import Path
import ast,hashlib,json,os,struct,zipfile,sys
ROOT=Path(__file__).parent/'Hyrule HUD Suite'
source=(ROOT/'hhs/core.py').read_text()
function_names=['nso_module','nso_segments','write_package','parse_ips32']
module=ast.parse(source)
functions=[node for node in module.body if isinstance(node,ast.FunctionDef) and node.name in function_names]
namespace={'pack':struct.pack,'pack_into':struct.pack_into,'sha256':hashlib.sha256,'ZipFile':zipfile.ZipFile,'ZipInfo':zipfile.ZipInfo,'ZIP_DEFLATED':zipfile.ZIP_DEFLATED,'require':lambda valid,msg:None if valid else (_ for _ in ()).throw(ValueError(msg))}
exec(compile(ast.fix_missing_locations(ast.Module(body=functions,type_ignores=[])),str(ROOT/'hhs/core.py'),'exec'),namespace)

def pack_nso(raw):
 return namespace['nso_module'](raw,'HyruleRupeeCounter',data_address=0x2000)

def release_info(show_max):
 name='Always-On Rupee Counter v0.9 - '+('Current & Max' if show_max else 'Current Only')+'.zip'
 file=next((p for p in [ROOT/'dist'/name,Path(__file__).parent/name,Path(os.environ.get('HHS_RUPEE_V09_DIR','.'))/name] if p.exists()),None)
 if file is None:raise FileNotFoundError(name)
 with zipfile.ZipFile(file) as z:
  nso=z.read(next(n for n in z.namelist() if n.endswith('/subsdk7')))
  ips=z.read(next(n for n in z.namelist() if n.endswith('.ips')))
 return nso,ips

if __name__=='__main__':
 for s in (0,1):
  base=Path(__file__).parent/'test.bin' if s==0 else Path(__file__).parent/'test_1.bin'
  if s==1:
   import build_clang
   # Need original source: the only actual Current/Max difference is a MOV W3 instruction.
   raw=bytearray(base.with_name('test.bin').read_bytes())
   # Find old const #0 and change to #1 in expected source fragment or use patch value original diff
   old,_=release_info(s)
   base_ver,_=release_info(0)
   a_off,_,a_size,_=struct.unpack_from('<4I',base_ver,0x10)
   b_off,_,b_size,_=struct.unpack_from('<4I',old,0x10)
   diff=[i for i,(a,b) in enumerate(zip(base_ver[a_off:a_off+a_size],old[b_off:b_off+b_size])) if a!=b]
   print('source variants byte offsets',diff)
   for i in diff:raw[i]=old[b_off+i]
   asm=bytes(raw)
  else:
   asm=base.read_bytes()
  nso=pack_nso(asm)
  original,_=release_info(s)
  print('variant',s,'exact NSO match',nso==original,'size',len(nso),len(original),'sha',hashlib.sha256(nso).hexdigest())
