"""Create the inputs in a portable text format. All indices are zero based."""
import math, random
from collections import deque
from pathlib import Path
# tag, nodes, radius, channels, slots, requests, busy probability, persistence, replicates
# Replicate r of a setting is seeded with index FIRST+r. Indices below FIRST
# were used only for pilot runs (choice of the route rule) and are not reported.
FIRST=1000
CASES=[
 ('tiny',6,.58,2,4,6,.30,.45,160),
 ('base',32,.30,3,8,32,.35,.60,200),
 ('small',16,.43,3,8,16,.35,.60,200),
 ('large',64,.214,3,8,64,.35,.60,200),
 ('dense',32,.42,3,8,32,.35,.60,200),
 ('light',32,.30,3,8,16,.35,.60,200),
 ('heavy',32,.30,3,8,56,.35,.60,200),
 ('clear',32,.30,3,8,32,0.,.60,200),
 ('busy',32,.30,3,8,32,.60,.60,200),
 ('iid',32,.30,3,8,32,.35,0.,200),
 ('sticky',32,.30,3,8,32,.35,.90,200),
 ('static',32,.30,3,8,32,.35,1.,200),
 ('short',32,.30,3,6,32,.35,.60,200),
 ('long',32,.30,3,12,32,.35,.60,200),
 ('single',32,.30,1,8,32,.35,.60,200)]
def distances(adj,u):
    d=[999]*len(adj)
    d[u]=0
    q=deque([u])
    while q:
        u=q.popleft()
        for v in adj[u]:
            if d[v]==999:
                q.append(v)
                d[v]=d[u]+1
    return d

def generate(out):
    for tag,n,r,K,T,M,b,rho,R in CASES:
        for i in range(R):
            geom=random.Random(f'geom:{n}:{FIRST+i}')
            traffic=random.Random(f'traffic:{n}:{FIRST+i}')
            pu=random.Random(f'pu:{n}:{FIRST+i}')
            while True:
                xy=[(geom.random(),geom.random()) for _ in range(n)]
                adj=[[v for v in range(n) if u!=v and math.dist(xy[u],xy[v])<=r] for u in range(n)]
                if max(distances(adj,0))<999:
                    break
            # Include all source-destination distances, even if a deadline is unreachable.
            req=traffic.sample([(u,v) for u in range(n) for v in range(n) if u!=v],M)
            zone=[int(x*3)*3+int(y*3) for x,y in xy]
            masks=[[0]*n for _ in range(T)]
            for z in range(9):
                for k in range(K):
                    rng=random.Random(pu.getrandbits(64))
                    busy=rng.random()<b
                    for t in range(T):
                        keep,new=rng.random(),rng.random()
                        if t and keep>=rho: busy=new<b
                        if not busy:
                            for u in range(n):
                                if zone[u]==z: masks[t][u]|=1<<k
            print(tag,i,n,K,T,M,file=out)
            for u in range(n): print(sum(1<<v for v in adj[u]),*xy[u],file=out)
            for row in masks: print(*row,file=out)
            for a,d in req: print(a,d,file=out)

if __name__=='__main__':
    with Path('instances.txt').open('w') as out: generate(out)
