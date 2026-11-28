"""Build wallet-color reward-only diagnostic from the *existing* Hyrule HUD Suite.

Requires the project's supported Keystone assembler and both known-good
v1.0 Wallet Upgrade Colors ZIPs. Keeps all original executable IPS hook bytes.
Run this tool from its project-root overlay path in the owner's workspace.
"""
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
import argparse
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from hhs import core, mods

PROJECT=Path(__file__).resolve().parents[1]

def read_one(archive:Path,suffix:str)->bytes:
 with ZipFile(archive) as z:
  assert z.testzip() is None
  names=[n for n in z.namelist() if n.endswith(suffix)]
  if len(names)!=1:raise ValueError(f'Expected one {suffix} in {archive}, got {names}')
  return z.read(names[0])

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('--baselines',type=Path,default=PROJECT/'dist')
 ap.add_argument('--out',type=Path,default=PROJECT/'test-builds'/'rupee-v11b')
 args=ap.parse_args()
 reg=core.load_registry(); args.out.mkdir(parents=True,exist_ok=True)
 baseline_ips=[];compiled=[]
 for variant in ('Current Only','Current & Max'):
  filename=f'Always-On Rupee Counter v1.0 - Wallet Upgrade Colors - {variant}.zip'
  path=args.baselines/filename
  if not path.exists():raise FileNotFoundError(f'Missing known-good v1.0: {path}')
  ips=read_one(path,'.ips')
  previous=read_one(path,'subsdk7')
  expected_ips='1982c7129cae8dfeed06a48feaf653daa6e5eff597e031968fe2b19e6c15dfa8'
  if sha256(ips).hexdigest()!=expected_ips:
   raise ValueError('v1.0 IPS fingerprint differs from the known-good Build 177 release; abort')
  key='rupee-current-only' if variant=='Current Only' else 'rupee-current-max'
  code=mods.module_text(reg,key)
  if not code[4:8]==(0x1000).to_bytes(4,'little') or len(code)>=4096:
   raise RuntimeError('Invalid .text page or module length')
  nso=core.nso_module(code,reg['mods']['rupee']['module_name'],data_address=0x2000)
  if nso==previous:raise ValueError('No code modification compared with v1.0')
  name=f'Always-On Rupee Counter v1.1b - Reward Color Sync - {variant} - TEST'
  note=PROJECT/'docs'/'RUPEE_V11B_RECOVERY.md'
  files={'README.txt':note.read_text(encoding='utf-8').replace('\n','\r\n').encode('utf-8'),
         f'exefs/{reg["game"]["build_id"]}.ips':ips, 'exefs/subsdk7':nso}
  out=args.out/f'{name}.zip'
  core.write_package(out,reg,name,files)
  assert read_one(out,'.ips')==ips
  assert read_one(out,'subsdk7')==nso
  print(name,'text',len(code), 'sha256',sha256(nso).hexdigest(), 'file',out)
  baseline_ips.append(ips); compiled.append(code)
 if baseline_ips[0]!=baseline_ips[1]:raise AssertionError('Unexpected IPS difference between variants')
 assert len(compiled[0])==len(compiled[1])
 differences=[i for i,(a,b) in enumerate(zip(compiled[0],compiled[1])) if a!=b]
 assert len(differences)==1,differences
 print('All offline checks passed. In-game testing is still required.')

if __name__=='__main__':main()
