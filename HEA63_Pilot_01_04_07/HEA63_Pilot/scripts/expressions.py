"""COMSOL expression strings, with units on distance/time. Does not solve the PDE."""
def geometrical_activation(rows):
    out=[]
    def v(n,x):
        out.append('    m.component("comp1").variable("pathA").set("'+n+'","'+x+'");')
    for j in (1,2,3):
        rr=[r for r in rows if int(r['layer'])==j]
        axis='x' if j==2 else 'y';along='y' if j==2 else 'x'
        start=-12 if j==2 else -8
        def choose(field,unit):
            expr='('+rr[-1][field]+'['+unit+'])'
            for idx in range(len(rr)-2,-1,-1):
                expr=f"if({axis}<({start+2*(idx+1)}[mm]),({rr[idx][field]}[{unit}]),{expr})"
            return expr
        v('ta'+str(j),choose('start_s','s'))
        v('tb'+str(j),choose('end_s','s'))
        v('s0p'+str(j),choose(along+'0','mm'))
        v('born'+str(j),f'ta{j}+abs({along}-s0p{j})/(5[mm/s])')
        v('loP'+str(j),f'max(ta{j},born{j}-pWidth/(10[mm/s]))')
        v('hiP'+str(j),f'min(tb{j},born{j}+pWidth/(10[mm/s]))')
        v('winP'+str(j),f'max(1e-10[s],hiP{j}-loP{j})')
        v('uP'+str(j),f'min(1,max(0,(t-loP{j})/winP{j}))')
        v('gP'+str(j),f'if((abs(x)<=12[mm])&&(abs(y)<=8[mm]),uP{j}^2*(3-2*uP{j}),0)')
        v('dgP'+str(j),f'if((abs(x)<=12[mm])&&(abs(y)<=8[mm]),6*uP{j}*(1-uP{j})/winP{j},0[1/s])')
    for j,w in enumerate(('1-gP1','gP1-gP2','gP2-gP3','gP3')):v('exposeP'+str(j),w)
    v('gBirth','if(z<2[mm],gP1,if(z<4[mm],gP2,gP3))')
    v('dgBirth','if(z<2[mm],dgP1,if(z<4[mm],dgP2,dgP3))')
    v('bCPilot','pDcap+(1-pDcap)*gBirth')
    v('bkPilot','pDk+(1-pDk)*gBirth')
    v('qAddPilot','rhoA*(1-pDcap)*dgBirth*(a_hRel(pFeed)-a_hRel(T))')
    v('qEnvPilot','pHconv*(pAmb-T)+pEmiss*5.670374419e-8[W/(m^2*K^4)]*(pAmb^4-T^4)')
    v('qFixPilot','pHfix*(pFix-T)')
    for x in out:
        if x.count('(')!=x.count(')'):raise ValueError(x)
    return '  static void pBirth(Model m){\n'+'\n'.join(out)+'\n  }\n'
