import json
from pathlib import Path
from .codes import *

def main():
    out={}
    for name,g in {**generators(),**scale_four()}.items():
        d,h=distance(g); pairs=locality_two(g); out[name]={'n':g.shape[1],'k':len(g),'d':d,'weight_count_at_d':h[d],'two_helper_coordinates':sum(p is not None for p in pairs),'generator':g.tolist()}
    Path('research/scaling.json').write_text(json.dumps(out,indent=2)+'\n');print({k:{a:b for a,b in v.items() if a!='generator'} for k,v in out.items()})
if __name__=='__main__':main()
