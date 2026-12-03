"""Equal-mass finite quadrature. Matched generic and process grids."""
from dataclasses import dataclass
@dataclass(frozen=True)
class Node:
    family:str
    length:float
    variance:float
    noise:float
    nu:float
    weight:float=1.
GRID=((.3,.5,.05,1.5),(1.,1.,.15,1.5),(3.,2.,.30,1.5),
      (.3,2.,.15,2.5),(1.,.5,.30,2.5),(3.,1.,.05,2.5))
def nodes(families):
    return tuple(Node(f,*v,weight=.5 if f=="P4" else 1.) for f in families for v in GRID)
