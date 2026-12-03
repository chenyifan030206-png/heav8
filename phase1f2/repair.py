"""Prespecified bounded interventions, fresh train/dev/final datasets."""
import hashlib
import json
from time import perf_counter
import torch
from torch import nn
from phase1f.model import GaussianPFN
from .common import ROOT,write

SHOTS=(2,4,6,8,12)
CFG=dict(hidden_dim=96,num_heads=4,num_layers=4,ffn_dim=192,dropout=.05)
VARIANTS=("A1","A2","A3","A4")


def episode(n,b,seed,case):
    g=torch.Generator().manual_seed(seed)
    x=torch.randn(b,n,2,generator=g).clamp(-2,2)
    q=torch.randn(b,8,2,generator=g).clamp(-2,2)
    if case=="radial":
        q=q/q.norm(dim=-1,keepdim=True).clamp_min(.001)*3
    sd=torch.full((b,1,1),.35)
    scale=torch.ones(b,2,1)
    if case in ("known","unknown"):
        scale[:,0]=.25;scale[:,1]=1.8
        sd[:]=.23
    w=torch.randn(b,2,1,generator=g)*scale
    mask=torch.rand(b,n,generator=g)>.15
    mask[:,0]=True
    y=(x@w)+(sd*torch.randn(b,n,1,generator=g))
    m,v=bayes(x,y,mask,q,sd,scale)
    supplied_sd,supplied_scale=sd,scale
    if case=="unknown":
        supplied_sd=torch.full_like(sd,.35)
        supplied_scale=torch.ones_like(scale)
    return x,y,mask,q,supplied_sd,supplied_scale,m,v


def bayes(x,y,mask,q,sd,scale):
    x,y,q,sd,scale=[i.double() for i in (x,y,q,sd,scale)]
    z=x*scale.transpose(1,2)*mask[:,:,None]/sd
    zq=q*scale.transpose(1,2)
    l=torch.linalg.cholesky(torch.eye(x.shape[-1],dtype=x.dtype)+z.transpose(1,2)@z)
    u=torch.linalg.solve_triangular(l,zq.transpose(1,2),upper=False)
    s=torch.linalg.solve_triangular(l,z.transpose(1,2)@(torch.where(mask[:,:,None],y,0)/sd),upper=False)
    return (u.transpose(1,2)@s).squeeze(-1),u.square().sum(1)+sd.squeeze(-1).square()


class Repair(GaussianPFN):
    def __init__(self,variant):
        super().__init__(CFG)
        self.variant=variant
        if variant=="A1":
            self.query=nn.Linear(7,96)
        if variant=="A2":
            self.query=nn.Linear(13,96)

    def forward(self,x,y,obs,q,sd,scale):
        if self.variant=="A3":
            return super().forward(x,y.squeeze(-1),obs,q)
        z=x*obs[:,:,None]; num=obs.sum(1)[:,None]
        aux=torch.cat([sd.squeeze(1),scale.squeeze(-1),num/12,1-obs.float().mean(1)[:,None]],dim=1)
        if self.variant=="A2":
            zz=z.transpose(1,2)@z
            zy=z.transpose(1,2)@torch.where(obs[:,:,None],y,0)
            aux=torch.cat([aux,zz.flatten(1)/num,zy.flatten(1)/num],dim=1)
        tok=self.token(torch.cat([x,torch.where(obs[:,:,None],y,0)],dim=2))
        tok=self.encoder(tok,src_key_padding_mask=~obs)
        query=self.query(torch.cat([q,aux[:,None,:].expand(-1,q.shape[1],-1)],dim=-1))
        out,_=self.readout(query,tok,tok,key_padding_mask=~obs,need_weights=False)
        pred=self.out(out+query)
        return pred[...,0],torch.nn.functional.softplus(pred[...,1])+1e-5


class Explicit(nn.Module):
    def __init__(self):
        super().__init__()
        self.map=nn.Sequential(nn.Linear(2,16),nn.Tanh(),nn.Linear(16,2))
    def forward(self,x,y,mask,q,sd,scale):
        return bayes(x+.15*self.map(x),y,mask,q+.15*self.map(q),sd,scale)


def kl(m,v,t,s):
    return (.5*((s+(t-m).square())/v-1+torch.log(v/s))).mean()


def examine(model,case,split,seed=91009):
    model.eval()
    with torch.inference_mode():
        for i,n in enumerate(SHOTS):
            args=episode(n,128,seed+i,case)
            start=perf_counter()
            m,v=model(*args[:6])
            yield dict(split=split,case=case,shots=n,standardized_rmse=float((m-args[6]).square().mean().sqrt()/1.4012758),
                       variance_relative=float(((v-args[7]).abs()/args[7]).mean()),
                       KL=float(kl(m,v,*args[6:])), inference_seconds=perf_counter()-start)


def run():
    torch.set_num_threads(2)
    results=[dict(variant="A0",split="frozen_historical",case="ordinary",standardized_rmse=.2312724010844797,
                  variance_relative=.3778014719486237,unique_tasks=1000,updates=1560,parameters=356258)]
    class Frozen(GaussianPFN):
        def forward(self,x,y,mask,q,sd,scale):
            return super().forward(x,y.squeeze(-1),mask,q)
    class Oracle(nn.Module):
        def forward(self,x,y,mask,q,sd,scale):
            return bayes(x,y,mask,q,sd,scale)
    runs=[("ordinary","development",881),("ordinary","final",91009),
          ("radial","final_shift",110091),("known","final_prior",220091),
          ("unknown","final_prior",220091)]
    checkpoint=ROOT.parent.parent/"phase1f_worktree/phase1f/local/gaussian_pfn.pt"
    if checkpoint.exists():
        expected=json.loads((ROOT.parent/"phase1f/analytic_gate.json").read_text())["weight_sha256"]
        if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=expected:
            raise ValueError("Frozen checkpoint mismatch")
        frozen=Frozen(CFG)
        frozen.load_state_dict(torch.load(checkpoint,weights_only=True))
        for case,split,seed in runs:
            results.extend(dict(variant="A0_frozen",unique_tasks=1000,updates=1560,parameters=356258,
                                **r) for r in examine(frozen,case,split,seed))
    else:
        results.append(dict(variant="A0_frozen",split="new_evaluation",case="checkpoint_missing"))
    for case,split,seed in runs:
        results.extend(dict(variant="oracle_supplied_prior",unique_tasks=0,updates=0,parameters=0,
                            **r) for r in examine(Oracle(),case,split,seed))
    for variant in VARIANTS:
        torch.manual_seed(8192)
        model=Explicit() if variant=="A4" else Repair(variant)
        opt=torch.optim.AdamW(model.parameters(),lr=.0003,weight_decay=.01)
        start=perf_counter()
        loops=12
        for epoch in range(loops):
            model.train()
            for i in range(65):
                n=SHOTS[i%5]
                case="known" if i%3==0 and variant!="A3" else "ordinary"
                seed=23000+i+(epoch*101 if variant=="A3" else 0)
                args=episode(n,16,seed,case)
                opt.zero_grad(set_to_none=True)
                loss=kl(*model(*args[:6]),*args[6:])
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
                opt.step()
        elapsed=perf_counter()-start
        for case,split,seed in runs:
            results.extend(dict(variant=variant,unique_tasks=(loops if variant=="A3" else 1)*1040,
                                updates=loops*65,parameters=sum(p.numel() for p in model.parameters()),
                                training_seconds=elapsed,**r) for r in examine(model,case,split,seed))
    write("original_pfn_repair_comparison.csv",results)


if __name__=="__main__":
    run()
