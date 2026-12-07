"""Reproduce v2.3 design, regression tests, held-out benchmark and local TLS."""
import os,sys,subprocess
from pathlib import Path

def main():
    root=Path(__file__).resolve().parents[1]
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1')
    subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=root,env=env,check=True)
    code='''from georf import shaping,tls_lab
from georf.shape_profile import MULTIPLIERS,IDS
from pathlib import Path
import json
m,ids,report,history=shaping.design()
if tuple(m)!=MULTIPLIERS or tuple(ids)!=IDS: raise RuntimeError('design differs from frozen public profile; numerical tie or library difference; do not silently change wire format')
for name,result in [('design-v23',dict(multipliers=m.tolist(),ids=ids.tolist(),candidate_results=report,accepted_swaps=len(history),objective_deltas=history)),('shaping-v23',shaping.benchmark()),('tls-v23',tls_lab.validate(True,'v4',security='category3'))]:
    Path('research',name+'.json').write_text(json.dumps(result,indent=2)+'\\n')
'''
    subprocess.run([sys.executable,'-c',code],cwd=root,env=env,check=True)
if __name__=='__main__':main()
