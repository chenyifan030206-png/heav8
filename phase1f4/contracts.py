from dataclasses import dataclass
import numpy as np
@dataclass(frozen=True)
class Query:
    x:np.ndarray
    recipe:np.ndarray
    response:np.ndarray
    def take(self,i):return Query(self.x[i],self.recipe[i],self.response[i])
@dataclass(frozen=True)
class Context:
    query:Query
    y:np.ndarray
@dataclass(frozen=True)
class QueryEvidence:
    context:Context
    stage:np.ndarray
    linked:np.ndarray
    def admitted(self,mode):
        allowed={"PRE_PROCESS":(),"POST_TRACK":("POST_TRACK",),"POST_BUILD":("POST_TRACK","POST_BUILD")}[mode]
        q=self.context.query
        sel=np.isin(self.stage,allowed)&self.linked&(q.response<2)&np.isfinite(self.context.y)
        return Context(q.take(sel),self.context.y[sel])
def concat(a,b):
    return Query(np.concatenate([a.x,b.x]),np.r_[a.recipe,b.recipe],np.r_[a.response,b.response])
