"""Deterministic analyses of the event log. Durations depend on hardware/load."""
import csv
from collections import Counter, defaultdict
import numpy as np
from validate import decode, frames
from generate import CASES

policies='free iam switch early frozen serial dual exact'.split()
repairers=('serial','dual','exact')
B=10000                       # bootstrap resamples
SEED=20261229

def reachable(s,d,N,K,T,adj,masks):
    """Can one packet go from s to d on an empty frame?"""
    cur={s}
    for t in range(T):
        new=set(cur)
        for u in cur:
            for v in range(N):
                if v not in new and (adj[u]>>v)&1 and masks[t][u]&masks[t][v]:new.add(v)
        cur=new
    return d in cur

info={}
for tag,rep,N,K,T,M,adj,masks,req in frames():
    info[tag,int(rep)]=(N,K,T,M,adj,masks,req)

rows=defaultdict(Counter)
times=defaultdict(list)
delays=Counter()
opt=np.loadtxt('tiny_optima.csv',delimiter=',',skiprows=1,dtype=int)[:,1]
for (tag,rep),(N,K,T,M,adj,masks,req) in info.items():
    z=rows[tag,rep]
    z['requests']=M
    z['feasible_alone']=sum(reachable(s,d,N,K,T,adj,masks) for s,d in req)

def finish(c,i,p,current,moves):
    """Totals for one policy on one frame, taken from its final schedule."""
    z=rows[c,i]
    z[p+'_hops']=sum(len(x) for x in current.values())
    z[p+'_finish']=sum(x[-1][0]+1 for x in current.values())
    if p=='exact':
        z['moved_packets']=len(moves)
        z['moved_again']=sum(1 for n in moves.values() if n>1)
        z['max_moves']=max(moves.values(),default=0)
    if c=='static':
        # Replay the plan made from the slot-1 map against the reference frame
        # with the same replicate index, where availability keeps evolving.
        truth=info['base',i][5]
        for x in current.values():
            clear=[(truth[t][u]&truth[t][v])>>k&1 for t,u,v,k in x]
            z[p+'_delivered']+=all(clear)
            z[p+'_busy_hops']+=len(clear)-sum(clear)

with open('events.csv') as inp:
    for r in csv.DictReader(inp):
        c,i,p,j=r['case'],int(r['rep']),r['policy'],int(r['i'])
        z=rows[c,i]
        if j==0: current={};moves=Counter()
        fresh,old=decode(r['fresh']),decode(r['old'])
        v=int(r['moved']);blocked=int(r['blocked']);phase=int(r['phase'])
        if c!='tiny':times[p].append(int(r['ns'])/1000)
        if p=='frozen' and blocked:
            # Fixed-history trial on a Frozen rejection. Never applied.
            z['blocked']+=1
            z['pairTests']+=int(r['joint'])
            z['survivors']+=int(r['targets']).bit_count()
            z['candidates']+=int(r['prior'])
            z['phase'+str(phase)]+=1
            z['filter_ns']+=int(r['filter_ns']); z['naive_ns']+=int(r['naive_ns'])
        elif fresh:
            z[p]+=1
            current[j]=fresh
            if v>=0:
                if p=='exact':
                    delta=old[-1][0]-current[v][-1][0]
                    z['delta']+=delta; z['later']+=int(delta>0); z['earlier']+=int(delta<0)
                    z['max_delay']=max(z['max_delay'],delta)
                    z['changed']+=len(set(old)^set(current[v]))
                    z['repairs']+=1
                    z['rerouted']+=int([a[2] for a in old]!=[a[2] for a in current[v]])
                    z['product']+=int(phase==3)
                    moves[v]+=1
                    if c!='tiny':delays[delta]+=1
                current[v]=old
        if j==info[c,i][3]-1:finish(c,i,p,current,moves)

extra=sorted(set().union(*(x.keys() for x in rows.values()))-set(policies))
keys=policies+extra
with open('per_frame.csv','w') as f:
    w=csv.writer(f);w.writerow(['case','rep']+keys)
    for (case,i),z in rows.items():w.writerow([case,i]+[z[k] for k in keys])

main=[c[0] for c in CASES if c[0]!='tiny']
allmain=sum((z for (tag,i),z in rows.items() if tag!='tiny'),Counter())
for k in ('max_delay','max_moves'):allmain[k]=max(z[k] for (tag,i),z in rows.items() if tag!='tiny')
print('MAIN settings',len(main),'frames',sum(1 for t,i in rows if t!='tiny'),'requests per policy',allmain['requests'])
print('MAIN totals',dict(sorted(allmain.items())))
print('Feasible on an empty frame %.2f%% of main requests'%(100*allmain['feasible_alone']/allmain['requests']))
print('Hops per admitted packet',{p:round(allmain[p+'_hops']/allmain[p],3) for p in policies})
print('Fixed history: repairable %d of %d Frozen rejections; joint search needed for %.1f%% of them'%(
    allmain['phase1']+allmain['phase2']+allmain['phase3'],allmain['blocked'],
    100*allmain['phase3']/(allmain['phase1']+allmain['phase2']+allmain['phase3'])))
print('Screen kept %.3f%%, time ratio %.3f'%(100*allmain['survivors']/allmain['candidates'],allmain['filter_ns']/allmain['naive_ns']))
print('Joint repair changes: %d, later %d, earlier %d, mean shift %.3f slots, largest delay %d, edits per change %.3f, rerouted %d, by joint search %d'%(
    allmain['repairs'],allmain['later'],allmain['earlier'],allmain['delta']/allmain['repairs'],allmain['max_delay'],
    allmain['changed']/allmain['repairs'],allmain['rerouted'],allmain['product']))
print('Moved packets %d, moved more than once %d (%.1f%%), most moves of one packet %d'%(
    allmain['moved_packets'],allmain['moved_again'],100*allmain['moved_again']/allmain['moved_packets'],allmain['max_moves']))
print('Finish-time shift of displaced packets (slots: count)',dict(sorted(delays.items())))
print('Time per request in microseconds (median, mean, p95, p99)')
for p in policies:print(p,*np.round([np.median(times[p]),np.mean(times[p]),*np.percentile(times[p],[95,99])],3))

def paired(a,b,idx):
    delta=a-b
    lo,hi=np.percentile(delta[idx].mean(1),[2.5,97.5])
    return delta.mean(),lo,hi,int(sum(delta>0)),int(sum(delta<0))
def text(v):return '%+.3f [%+.3f, %+.3f] wins %d losses %d'%v

summary={}
for tag,n,r,K,T,M,b,rho,R in CASES:
    Z=[rows[tag,i] for i in range(R)]
    x={k:np.array([z[k] for z in Z]) for k in keys}
    if tag=='tiny':
        print('\ntiny offline',opt.sum(),opt.mean())
        for k in policies:
            print(k,x[k].sum(),x[k].mean(),sum(x[k]==opt),max(opt-x[k]))
        continue
    idx=np.random.default_rng(SEED).integers(0,R,size=(B,R))
    d={k:x[k].mean() for k in policies}
    for k in policies[:-1]:
        for suffix,val in zip(('diff','lo','hi','wins','losses'),paired(x['exact'],x[k],idx)):
            d[k+'_'+suffix]=val
    for suffix,val in zip(('diff','lo','hi','wins','losses'),paired(x['frozen'],x['early'],idx)):
        d['rule_'+suffix]=val
    def ratio(a,b):
        test=a[idx].sum(1)/b[idx].sum(1)
        return a.sum()/b.sum(), *np.percentile(test,[2.5,97.5])
    for k in ['phase1','phase2','phase3','blocked','repairs','product','later','rerouted','delta','changed','survivors','candidates','filter_ns','naive_ns','requests','feasible_alone','moved_packets','moved_again']:
        d[k]=x[k].sum()
    d['M']=M
    print('\n'+tag,' '.join(f'{d[k]:.3f}' for k in policies))
    print('  joint repair minus frozen    ',text(paired(x['exact'],x['frozen'],idx)))
    print('  joint repair minus two orders',text(paired(x['exact'],x['dual'],idx)))
    print('  frozen minus earliest arrival',text(paired(x['frozen'],x['early'],idx)))
    print('  feasible alone %.1f%%, hops per packet frozen %.3f early %.3f'%(100*d['feasible_alone']/d['requests'],x['frozen_hops'].sum()/x['frozen'].sum(),x['early_hops'].sum()/x['early'].sum()))
    if tag=='base':
        for k in policies[:-1]:print('  joint repair minus %-7s'%k,text(tuple(d[k+'_'+s] for s in ('diff','lo','hi','wins','losses'))))
        print('  two orders minus new first   ',text(paired(x['dual'],x['serial'],idx)))
        print('  degree penalty minus free    ',text(paired(x['iam'],x['free'],idx)))
        print('  totals',{k:int(x[k].sum()) for k in policies},'of',int(x['requests'].sum()))
        print('  fixed history',{k:int(d[k]) for k in ('blocked','phase1','phase2','phase3')})
        print('  repairs per blocked, CI',ratio(x['phase1']+x['phase2']+x['phase3'],x['blocked']))
        print('  joint only per blocked, CI',ratio(x['phase3'],x['blocked']))
        print('  committed',{k:int(d[k]) for k in ('repairs','product','later','rerouted','delta','changed')})
    if tag=='static':
        # Plans made from the slot-1 map, replayed against evolving availability.
        print('  STALE MAP replay against the reference frames')
        for p in policies:
            print('   %-7s planned %.3f delivered %.3f (%.1f%%), hops on a busy channel %.1f%%'%(p,x[p].mean(),x[p+'_delivered'].mean(),
                  100*x[p+'_delivered'].sum()/x[p].sum(),100*x[p+'_busy_hops'].sum()/x[p+'_hops'].sum()))
        print('   delivered, joint repair minus frozen    ',text(paired(x['exact_delivered'],x['frozen_delivered'],idx)))
        print('   delivered, joint repair minus two orders',text(paired(x['exact_delivered'],x['dual_delivered'],idx)))
        for p in policies:d[p+'_delivered']=x[p+'_delivered'].mean()
    summary[tag]=d
cols=list(summary['base'])
with open('summary.csv','w') as f:
    w=csv.writer(f);w.writerow(['case']+cols)
    for k,v in summary.items():w.writerow([k]+[v[c] for c in cols])
