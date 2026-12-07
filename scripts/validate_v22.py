"""Reproduce v2.2 local validation; never treats missing tools as a pass."""
import json,subprocess,sys,os
from pathlib import Path

def main():
    root=Path(__file__).resolve().parents[1]
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1')
    subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=root,env=env,check=True)
    command="""from georf import selection,pilot_budget,tls_lab
from pathlib import Path
import json
for name,fn in [('selection-v22',selection.benchmark),('pilot-budget-v22',pilot_budget.benchmark),('tls-v22',lambda:tls_lab.validate(True,'v3',security='category3'))]:
    Path('research',name+'.json').write_text(json.dumps(fn(),indent=2)+'\\n')
"""
    subprocess.run([sys.executable,'-c',command],cwd=root,env=env,check=True)
if __name__=='__main__':main()
