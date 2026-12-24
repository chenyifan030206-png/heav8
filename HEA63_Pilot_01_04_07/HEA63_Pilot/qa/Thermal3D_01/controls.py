from field import *
def archive(job):
    p=Path('../../jobs')/job/'result.mph'
    line=next(r for r in csv.DictReader(open('../R02_review/ledger.csv')) if r['job']==job)
    assert hashlib.sha256(p.read_bytes()).hexdigest()==line['mph']
    h=pd.read_csv('../'+job+'/history.csv')
    z=zipfile.ZipFile(p);assert z.read('mesh1.mphbin')==d.m
    rows=[]
    for k in range((len(h)+53)//54):
        a=z.read('solutionblock%d.mphbin'%(k+1))
        n=min(54,len(h)-len(rows))
        for l in range(n):
            off=a.index(struct.pack('<i',19650))+4+l*157205
            assert struct.unpack_from('<i',a,off-4)[0]==19650
            rows.append(np.frombuffer(a,'<f8',19650,off)[d.order])
    u=np.stack(rows)
    errors=[np.abs(fnc(u[:,ids],axis=1)-h[prefix+name]).max() for ids,name in [(d.ssnodes,'domSS'),(d.anodes,'rawA')] for prefix,fnc in [('Min',np.min),('Max',np.max)]]
    old=d.T;d.T=u
    errors.append(np.abs(d.sample(d.pts)-h[['entry%d'%i for i in range(6)]].values).max())
    d.T=old
    print(job,errors,flush=True)
    assert max(errors)<1e-6
    return h,u,line,max(errors)
rows=[]
for job in ['R02_A02_local','R02_A01_time','R02_A01_local','R02_A01_full','R02_A01_order']:
    h,U,l,err=archive(job)
    a=pd.DataFrame([summarize(u) for u in U],columns=fields)
    a.insert(0,'ms',h.TIMES*1000)
    a['beam_base_W']=h.beam0;a['beam_A_W']=h.beam1
    a['maxSS_K']=h.MaxdomSS
    a.to_csv(job+'.csv',index=False)
    r=dict(job=job,archive=l['mph'],status=l['status'],check_K=err,minSS_K=h.MindomSS.min(),rawA_max_K=h.MaxrawA.max(),first_hot_ms=a.ms[a.n1708_top>0].min(),first_two_ms=a.ms[a.n1708_top==2].min(),two_frames=(a.n1708_top==2).sum())
    r.update(a.iloc[-1].to_dict());rows.append(r)
    print(a.groupby('n1708_top').ms.agg(['min','max','size']),flush=True)
    pd.DataFrame(rows).to_csv('controls.csv',index=False)

