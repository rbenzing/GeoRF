"""Exhaustive puncturing study of the public short evaluation code.
Offline algebraic analysis, not a new wire profile.
"""
import numpy as np
from .glued import GluedCode
from .codes import rank

def study():
    out=[]
    for fiber in [(0,1,2),(0,1,2,3),(0,1,2,3,4)]:
        c=GluedCode(fiber=fiber,affine=True)
        for count in range(3,6):
            # Preserve complete fibers, not arbitrary individual symbols.
            for ids in __import__('itertools').combinations(range(5),count):
                ix=[i*len(fiber)+j for i in ids for j in range(len(fiber))]
                g=c.G[:,ix];k=rank(g,5)
                if k!=c.k:continue
                d=int(np.count_nonzero(c.words[1:,ix],axis=1).min())
                out.append(dict(fiber=list(fiber),charts=list(ids),n=len(ix),k=k,d=d,rate=k/len(ix),local_helpers=2 if len(fiber)>2 else None))
    return out
