"""Run all local research evidence generators; any failure exits nonzero."""
import json,sys,subprocess
from pathlib import Path

def main():
    root=Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=root,check=True)
    subprocess.run([sys.executable,'-c',"from georf import polar_ref,block_channel,tls_lab; import json; from pathlib import Path; [(Path('research')/(n+'.json')).write_text(json.dumps(f(),indent=2)+'\\n') for n,f in [('polar-v21',polar_ref.benchmark),('block-channel-v21',block_channel.benchmark),('tls-v21',lambda:tls_lab.validate(True,security='category3'))]]"],cwd=root,check=True)
if __name__=='__main__':main()
