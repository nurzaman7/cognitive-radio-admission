"""Deterministic analyses of the event log. Durations depend on hardware/load."""
import csv
from collections import Counter, defaultdict
import numpy as np
from validate import decode
from generate import CASES

policies='free iam switch frozen serial dual exact'.split()
rows=defaultdict(Counter)
times=defaultdict(list)
opt=np.loadtxt('tiny_optima.csv',delimiter=',',skiprows=1,dtype=int)[:,1]
with open('events.csv') as inp:
    for r in csv.DictReader(inp):
        c,i,p,j=r['case'],int(r['rep']),r['policy'],int(r['i'])
        z=rows[(c,i)]
        if j==0: current={}
        fresh,old=decode(r['fresh']),decode(r['old'])
        v=int(r['moved']);blocked=int(r['blocked']);phase=int(r['phase'])
        if c!='tiny':times[p].append(int(r['ns'])/1000)
        if p=='frozen' and blocked:
            z['blocked']+=1
            z['pairTests']+=int(r['joint'])
            z['survivors']+=int(r['targets']).bit_count()
            z['candidates']+=int(r['prior'])
            z['phase'+str(phase)]+=1
            z['filter_ns']+=int(r['filter_ns']); z['naive_ns']+=int(r['naive_ns'])
            continue
        if not fresh:continue
        z[p]+=1
        current[j]=fresh
        if v>=0:
            if p=='exact':
                delta=old[-1][0]-current[v][-1][0]
                z['delta']+=delta; z['later']+=int(delta>0)
                z['changed']+=len(set(old)^set(current[v]))
                z['repairs']+=1
                z['rerouted']+=int([a[2] for a in old]!=[a[2] for a in current[v]])
                z['product']+=int(phase==3)
            current[v]=old
keys=policies+sorted(set().union(*(x.keys() for x in rows.values()))-set(policies))
with open('per_frame.csv','w') as f:
    w=csv.writer(f);w.writerow(['case','rep']+keys)
    for (case,i),z in rows.items():w.writerow([case,i]+[z[k] for k in keys])
allmain=sum((z for (tag,i),z in rows.items() if tag!='tiny'),Counter())
print('MAIN totals',allmain)
print('Screen kept %.3f%%, time ratio %.3f'%(100*allmain['survivors']/allmain['candidates'],allmain['filter_ns']/allmain['naive_ns']))
print('Time per request in microseconds (median, mean, p95, p99)')
for p,t in times.items():print(p,*np.round([np.median(t),np.mean(t),*np.percentile(t,[95,99])],3))
summary={}
for tag,n,r,K,T,M,b,rho,R in CASES:
    Z=[rows[tag,i] for i in range(R)]
    x={k:np.array([z[k] for z in Z]) for k in keys}
    if tag=='tiny':
        print('tiny offline',opt.sum(),opt.mean())
        for k in policies:
            print(k,x[k].sum(),x[k].mean(),sum(x[k]==opt),max(opt-x[k]))
        continue
    idx=np.random.default_rng(20261229).integers(0,R,size=(10000,R))
    d={}
    for k in policies:d[k]=x[k].mean()
    for k in policies[:-1]:
        delta=x['exact']-x[k]
        lo,hi=np.percentile(delta[idx].mean(1),[2.5,97.5])
        for suffix,val in [('diff',delta.mean()),('lo',lo),('hi',hi),('wins',sum(delta>0)),('losses',sum(delta<0))]:
            d[k+'_'+suffix]=val
    def ratio(a,b):
        test=a[idx].sum(1)/b[idx].sum(1)
        return a.sum()/b.sum(), *np.percentile(test,[2.5,97.5])
    for k in ['phase1','phase2','phase3','blocked','repairs','product','later','rerouted','delta','changed','survivors','candidates','filter_ns','naive_ns']:
        d[k]=x[k].sum()
    d['M']=M
    print(tag,' '.join(f'{d[k]:.3f}' for k in policies),'exact minus frozen/dual, mean, lower, upper, wins, losses',*[tuple(round(float(d[k+'_'+s]),3) for s in ('diff','lo','hi','wins','losses')) for k in ['frozen','dual']])
    if tag=='base':
        print(d)
        print('base repairs per blocked, CI',ratio(x['phase1']+x['phase2']+x['phase3'],x['blocked']))
        print('joint only',ratio(x['phase3'],x['blocked']))
        print('exact mean CI',np.percentile(x['exact'][idx].mean(1),[2.5,97.5]))
    summary[tag]=d
with open('summary.csv','w') as f:
    w=csv.writer(f);w.writerow(['case']+list(summary['base']))
    for k,v in summary.items():w.writerow([k]+list(v.values()))
