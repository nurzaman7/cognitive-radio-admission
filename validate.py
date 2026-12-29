"""Independent certificate checks and exhaustive tiny-frame oracle, Python 3."""
import csv, itertools
from collections import Counter

def frames():
    with open('instances.txt') as f:
        for line in f:
            tag,rep,n,k,t,m=line.split()
            n,k,t,m=map(int,(n,k,t,m))
            adj=[int(next(f).split()[0]) for _ in range(n)]
            masks=[list(map(int,next(f).split())) for _ in range(t)]
            req=[tuple(map(int,next(f).split())) for _ in range(m)]
            yield tag,rep,n,k,t,m,adj,masks,req

def decode(text):
    return tuple(tuple(map(int,item.split('.'))) for item in text.split('|') if item)

def same_slot_ok(x,y,adj):
    t,u,v,c=x
    _,w,z,d=y
    if {u,v}&{w,z}:return False
    return c!=d or not ((adj[v]>>w)&1 or (adj[z]>>u)&1)

def compatible(p,q,adj):
    return all(t[0]!=s[0] or same_slot_ok(t,s,adj) for t in p for s in q)

def valid(path,request,N,K,T,adj,masks):
    v,dst=request
    last=-1
    seen={v}
    for t,u,w,c in path:
        assert last<t<T and u==v and 0<=w<N and w not in seen and 0<=c<K
        assert (adj[u]>>w)&1 and (masks[t][u]&masks[t][w])>>c&1
        last,v=t,w
        seen.add(w)
    assert v==dst

def enumerate_paths(pair,N,K,T,adj,masks):
    s,d=pair
    def extend(u,after,seen,p):
        if u==d:
            yield p
            return
        for t,v,k in itertools.product(range(after,T),range(N),range(K)):
            if v not in seen and (adj[u]>>v)&1 and (masks[t][u]&masks[t][v])>>k&1:
                yield from extend(v,t+1,seen|{v},p+((t,u,v,k),))
    return list(extend(s,0,{s},()))

def brute_decision(i,P,S,adj):
    # Explicitly test each path against all reservations. A feasible pair
    # must fit the unchanged paths AND be compatible with one another.
    candidates=0
    success=False
    for p in P[i]:
        clash=[j for j,r in S.items() if not compatible(p,r,adj)]
        if not clash:return True,0,False
        if len(clash)==1:
            j=clash[0];candidates|=1<<j
            if not success:
                success=any(compatible(p,q,adj) and all(h==j or compatible(q,r,adj)
                            for h,r in S.items()) for q in P[j])
    return False,candidates,success

def offline(P,adj):
    # Branch and bound over every path and a reject option for each demand.
    order=sorted(P,key=len)
    best=0
    def visit(i,S):
        nonlocal best
        best=max(best,len(S))
        if len(S)+len(order)-i<=best:return
        for p in order[i]:
            if all(compatible(p,q,adj) for q in S):
                visit(i+1,S+[p])
                if len(S)+len(order)-i<=best:return
        visit(i+1,S)
    visit(0,[])
    return best

def main():
    if not __debug__:raise RuntimeError('Validation requires Python assertions')
    totals=Counter()
    with open('events.csv') as f,open('tiny_optima.csv','w') as output:
        reader=csv.DictReader(f)
        print('rep,optimum',file=output)
        for tag,rep,N,K,T,M,adj,masks,req in frames():
            totals['frames']+=1
            if tag=='tiny':
                P=[enumerate_paths(q,N,K,T,adj,masks) for q in req]
                opt=offline(P,adj)
                print(rep,opt,sep=',',file=output)
                totals['tiny_offline_instances']+=1
            for policy in ('free','iam','switch','early','frozen','serial','dual','exact'):
                S={}
                for i in range(M):
                    row=next(reader)
                    assert (row['case'],row['rep'],row['policy'],int(row['i']))==(tag,rep,policy,i)
                    assert int(row['prior'])==len(S)
                    totals['events']+=1
                    blocked=bool(int(row['blocked']))
                    j=int(row['moved'])
                    p,r=decode(row['fresh']),decode(row['old'])
                    if tag=='tiny' and policy in ('early','frozen','serial','dual','exact'):
                        direct,target,fix=brute_decision(i,P,S,adj)
                        assert direct!=blocked
                        totals['exhaustive_direct_checks']+=1
                        if blocked and policy!='early':
                            assert int(row['targets'])==target
                            totals['exhaustive_candidate_checks']+=1
                        if policy in ('exact','frozen'):
                            assert bool(p)==(direct or fix)
                            totals['exhaustive_decisions']+=1
                            if blocked:totals['exhaustive_blocked_decisions']+=1
                    assert bool(p)==(not blocked or j>=0) and bool(r)==(j>=0)
                    if not p:continue
                    assert (j<0 and not blocked) or (j in S and blocked)
                    # Unchanged paths remain mutually compatible by induction.
                    valid(p,req[i],N,K,T,adj,masks)
                    assert all(k==j or compatible(p,q,adj) for k,q in S.items())
                    if j>=0:
                        valid(r,req[j],N,K,T,adj,masks)
                        assert r!=S[j] and compatible(p,r,adj)
                        assert all(k==j or compatible(r,q,adj) for k,q in S.items())
                        totals['repair_certificates']+=1
                        if policy=='frozen':continue # hypothetical only
                        S[j]=r
                    S[i]=p
                    totals['committed_admissions']+=1
                if tag=='tiny':assert len(S)<=opt
        assert next(reader,None) is None
    assert totals['frames']==2960 and totals['events']==762880
    for k,v in totals.items():print(k,v)
    print('All checks passed.')

if __name__=='__main__':main()
