// g++ -O3 -std=c++17 scheduler.cpp -o scheduler
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
using namespace std;
using Mask=uint64_t;
using Clock=chrono::steady_clock;
using Path=vector<int>;
inline Mask bit(int i){return Mask(1)<<i;}
inline int countbits(Mask x){return __builtin_popcountll(x);}
struct Action {int u,v,k,t; Mask blockers;};
struct Demand {int s,d;};
struct Proposal {
    Path fresh,old;
    int moved=-1, eligible=0, joint=0, calls=0;
    Mask targets=0; int phase=0;
};
struct Frame {
    int n,K,T,m,rep;
    string tag;
    vector<Mask> adj;
    vector<Demand> req;
    vector<Action> a;
    vector<vector<int>> out,slot;
    vector<Path> paths;
    Mask admitted=0;
    bool read(istream& in){
        if(!(in>>tag>>rep>>n>>K>>T>>m)) return false;
        assert(n<=64 && m<=64 && T<=16 && K<=3);
        adj.resize(n);
        double x,y;
        for(auto &b:adj) in>>b>>x>>y;
        out.assign(n*T,{}); slot.assign(T,{}); a.clear();
        for(int t=0;t<T;t++){
            vector<int> avail(n); for(int &v:avail) in>>v;
            for(int u=0;u<n;u++) for(int v=0;v<n;v++) if(adj[u]&bit(v))
                for(int k=0;k<K;k++) if(avail[u]&avail[v]&(1<<k)){
                    out[t*n+u].push_back(a.size()); slot[t].push_back(a.size());
                    a.push_back({u,v,k,t,0});
                }
        }
        req.resize(m); for(auto &q:req) in>>q.s>>q.d;
        assert(in); return true;
    }
    bool conflict(const Action &e,const Action &f) const {
        return e.u==f.u || e.v==f.v || e.u==f.v || e.v==f.u ||
               (e.k==f.k && ((adj[e.u]&bit(f.v)) || (adj[f.u]&bit(e.v))));
    }
    void mark(const Path& p,Mask id,bool add){
        for(int h:p) for(int j:slot[a[h].t]) if(conflict(a[h],a[j])){
            if(add) a[j].blockers|=id;
            else a[j].blockers&=~id;
        }
    }
    void commit(int i,const Proposal& p){
        if(p.fresh.empty())return;
        if(p.moved>=0){
            mark(paths[p.moved],bit(p.moved),false);
            paths[p.moved]=p.old;
            mark(p.old,bit(p.moved),true);
        }
        paths[i]=p.fresh; admitted|=bit(i); mark(p.fresh,bit(i),true);
    }
    // Earliest arrival: retain the first predecessor reaching each vertex.
    Path earliest(Demand q,Mask ignore=0)const{
        Mask seen=bit(q.s);
        int prev[64];
        for(int t=0;t<T;t++){
            Mask active=seen;
            while(active){
                int u=__builtin_ctzll(active); active&=active-1;
                for(int h:out[t*n+u]){
                    auto &e=a[h]; if((seen&bit(e.v)) || (e.blockers&~ignore))continue;
                    seen|=bit(e.v);prev[e.v]=h;
                    if(e.v==q.d){
                        Path p;
                        for(int v=q.d;v!=q.s;v=a[prev[v]].u)p.push_back(prev[v]);
                        reverse(p.begin(),p.end());return p;
                    }
                }
            }
        }
        return {};
    }
    // Fewest hops, then earliest arrival. Each relay is reached as early as
    // its hop count allows; ties keep the first action in slot order.
    Path minhop(Demand q,Mask ignore=0)const{
        constexpr int INF=1000000;
        int best[17*64];
        fill(best,best+(T+1)*n,INF);
        best[q.s]=0;
        for(int t=0;t<T;t++){
            copy_n(best+t*n,n,best+(t+1)*n);
            for(int h:slot[t]){
                auto &e=a[h]; if(e.blockers&~ignore)continue;
                if(best[t*n+e.u]+1<best[(t+1)*n+e.v])best[(t+1)*n+e.v]=best[t*n+e.u]+1;
            }
        }
        int hops=best[T*n+q.d]; if(hops>=INF)return {};
        int t=1; while(best[t*n+q.d]!=hops)t++;
        Path p; int v=q.d;
        // Layer t holds the hop counts after slot t-1.
        while(v!=q.s){
            if(best[(t-1)*n+v]==hops){t--;continue;}
            int pick=-1;
            for(int x:slot[t-1]){
                auto &e=a[x];
                if(e.v==v && !(e.blockers&~ignore) && best[(t-1)*n+e.u]==hops-1){pick=x;break;}
            }
            assert(pick>=0);
            p.push_back(pick);v=a[pick].u;hops--;t--;
        }
        reverse(p.begin(),p.end());return p;
    }
    // Reverse reachability for a latest-departing incumbent path.
    Path late(Demand q,Mask ignore)const{
        Mask seen=bit(q.d);
        int succ[64];
        for(int t=T-1;t>=0;t--){
            Mask prev=seen;
            for(int h:slot[t]){
                auto &e=a[h];
                if((seen&bit(e.u)) || !(prev&bit(e.v)) || (e.blockers&~ignore))continue;
                seen|=bit(e.u);succ[e.u]=h;
                if(e.u==q.s){
                    Path p;
                    for(int v=q.s;v!=q.d;v=a[succ[v]].v)p.push_back(succ[v]);
                    return p;
                }
            }
        }
        return {};
    }
    // Minimum channel changes, then minimum hops, then earliest finish.
    Path switches(Demand q) const {
        constexpr int INF=1000000;
        int L=n*(K+1);
        vector<int> val(L,INF), choice(T*L,-1);
        for(int k=0;k<=K;k++)val[q.d*(K+1)+k]=0;
        for(int t=T-1;t>=0;t--){
            auto next=val;
            for(int h:slot[t]){
                auto &e=a[h]; if(e.blockers)continue;
                int cost=next[e.v*(K+1)+e.k]+32+(e.v==q.d?t+1:0);
                for(int k=0;k<=K;k++){
                    int cand=cost+((k!=K && k!=e.k)?1024:0), j=e.u*(K+1)+k;
                    if(cand<val[j]){val[j]=cand;choice[t*L+j]=h;}
                }
            }
        }
        int j=q.s*(K+1)+K; Path p; // index K means no previous channel
        if(val[j]>=INF)return {};
        for(int t=0;t<T;t++){
            int h=choice[t*L+j]; if(h<0)continue;
            p.push_back(h);j=a[h].v*(K+1)+a[h].k;
        }
        return p;
    }
    Path greedy(Demand q,bool penalty)const{
        vector<int> d(n,999),queue{q.d};d[q.d]=0;
        for(size_t j=0;j<queue.size();j++){
            int u=queue[j];
            for(int v=0;v<n;v++)if((adj[u]&bit(v)) && d[v]==999){
                d[v]=d[u]+1;queue.push_back(v);
            }
        }
        Path p; int u=q.s,t=0;
        while(u!=q.d){
            int w[64]={},first[64]={};
            for(int x=t;x<T;x++)for(int h:out[x*n+u]){
                auto &e=a[h];
                if(!e.blockers && d[e.v]<d[u] && !w[e.v]++)first[e.v]=h;
            }
            int best=-1000,hop=-1;
            for(int v=0;v<n;v++)if(w[v]){
                int val=w[v]-((penalty&&v!=q.d)?countbits(adj[v]):0);
                if(val>best){best=val;hop=first[v];}
            }
            if(hop<0)return {};
            p.push_back(hop);t=a[hop].t+1;u=a[hop].v;
        }
        return p;
    }
    Mask screen(Demand q)const{
        Mask reach[64]={};reach[q.s]=admitted;
        Mask active=bit(q.s);
        for(int t=0;t<T;t++){
            Mask prev[64];copy_n(reach,n,prev);
            Mask todo=active;
            while(todo){
                int u=__builtin_ctzll(todo);todo&=todo-1;
                for(int h:out[t*n+u]){
                    auto &e=a[h]; if(reach[e.v]==admitted)continue;
                    Mask b=e.blockers;
                    if(!b)reach[e.v]|=prev[u];
                    else if(!(b&(b-1)))reach[e.v]|=prev[u]&b;
                    if(reach[e.v])active|=bit(e.v);
                }
            }
            if(reach[q.d]==admitted)break;
        }
        return reach[q.d];
    }
    // Individual suffix feasibility, ignoring the other packet.
    vector<Mask> suffix(int dst,Mask ignore)const{
        vector<Mask> ok(T+1,bit(dst));
        for(int t=T-1;t>=0;t--){
            ok[t]=ok[t+1];
            for(int h:slot[t]){
                auto &e=a[h];
                if(!(e.blockers&~ignore) && (ok[t+1]&bit(e.v)))ok[t]|=bit(e.u);
            }
        }
        return ok;
    }
    void erase_cycles(Path& p)const{
        Path simple;
        for(int h:p){
            auto it=find_if(simple.begin(),simple.end(),[&](int j){return a[j].u==a[h].v;});
            if(it!=simple.end())simple.erase(it,simple.end());
            else simple.push_back(h);
        }
        p=std::move(simple);
    }
    bool product(Demand x,int victim,Proposal& ans)const{
        const auto y=req[victim];Mask ignore=bit(victim);
        auto X=suffix(x.d,ignore),Y=suffix(y.d,ignore);
        vector<Mask> dead(T*n,0);
        Path p,r;
        auto visit=[&](auto&& self,int t,int u,int v)->bool{
            if(u==x.d && v==y.d)return true;
            if(t==T || (dead[t*n+u]&bit(v)))return false;
            ans.calls++;
            const auto& U=out[t*n+u]; const auto& V=out[t*n+v];
            for(int i=-1;i<int(U.size());i++){
                if(i>=0 && u==x.d)break;
                int h=i<0?-1:U[i],b=h<0?u:a[h].v;
                if(!(X[t+1]&bit(b)) || (h>=0 && (a[h].blockers&~ignore)))continue;
                for(int j=-1;j<int(V.size());j++){
                    if(j>=0 && v==y.d)break;
                    int l=j<0?-1:V[j],c=l<0?v:a[l].v;
                    if(!(Y[t+1]&bit(c)) || (l>=0 && (a[l].blockers&~ignore)))continue;
                    if(h>=0 && l>=0 && conflict(a[h],a[l]))continue;
                    if(self(self,t+1,b,c)){
                        if(h>=0)p.push_back(h);
                        if(l>=0)r.push_back(l);
                        return true;
                    }
                }
            }
            dead[t*n+u]|=bit(v);
            return false;
        };
        if(!visit(visit,0,x.s,y.s))return false;
        reverse(p.begin(),p.end());reverse(r.begin(),r.end());
        erase_cycles(p);erase_cycles(r);
        ans.fresh=p;ans.old=r;ans.moved=victim;
        return true;
    }
    // First try the newcomer alone after releasing one reservation. If every
    // serial placement fails, try the product search over those same IDs.
    Proposal repair(int i,int level,bool use_filter){
        Proposal ans;
        if(!admitted)return ans;
        Mask candidates=use_filter?screen(req[i]):admitted;
        ans.targets=candidates;ans.eligible=countbits(candidates);
        Mask viable=0;
        while(candidates){
            int j=__builtin_ctzll(candidates);candidates&=candidates-1;
            // Without the filter, a plain reachability search decides whether
            // releasing j opens any route before the route rule is applied.
            if(!use_filter && earliest(req[i],bit(j)).empty())continue;
            Path p=minhop(req[i],bit(j)); assert(!p.empty());
            viable|=bit(j);
            mark(p,bit(i),true);
            Path r=minhop(req[j],bit(j));
            mark(p,bit(i),false);
            if(!r.empty()){
                ans.fresh=p; ans.old=r;ans.moved=j;ans.phase=1;
                return ans;
            }
        }
        if(level>=2){
            for(Mask b=viable;b;b&=b-1){
                int j=__builtin_ctzll(b);
                Path r=late(req[j],bit(j)); assert(!r.empty());
                // A separate temporary ID is used for this candidate.
                mark(r,bit(i),true);
                Path p=minhop(req[i],bit(j));
                mark(r,bit(i),false);
                if(!p.empty()){
                    ans.fresh=p;ans.old=r;ans.moved=j;ans.phase=2;return ans;
                }
            }
        }
        if(level==3)while(viable){
            int j=__builtin_ctzll(viable);viable&=viable-1;
            ans.joint++;
            if(product(req[i],j,ans)){ans.phase=3;break;}
        }
        return ans;
    }
    void encode(ostream& os,const Path& p)const{
        for(int h:p){auto &e=a[h];os<<e.t<<'.'<<e.u<<'.'<<e.v<<'.'<<e.k<<'|';}
    }
    void run(const string& policy,ostream& os){
        admitted=0;paths.assign(m,{});for(auto &e:a)e.blockers=0;
        for(int i=0;i<m;i++){
            auto start=Clock::now();
            Proposal p;
            if(policy=="iam" || policy=="free") p.fresh=greedy(req[i],policy=="iam");
            else if(policy=="switch")p.fresh=switches(req[i]);
            else if(policy=="early")p.fresh=earliest(req[i]);
            else p.fresh=minhop(req[i]);
            bool blocked=p.fresh.empty();
            if(blocked && (policy=="exact" || policy=="serial" || policy=="dual"))p=repair(i,policy=="exact"?3:policy=="dual"?2:1,true);
            int prior=countbits(admitted);
            commit(i,p);
            auto ns=[](auto since){return chrono::duration_cast<chrono::nanoseconds>(Clock::now()-since).count();};
            auto elapsed=ns(start);
            long long filt=0,naive=0;
            if(blocked && policy=="frozen"){
                Proposal ref;
                for(int r=0;r<2;r++){
                    auto then=Clock::now();
                    bool fast=(i+rep+r)%2==0;
                    auto test=repair(i,3,fast);
                    auto stamp=ns(then);
                    if(fast){p=test;filt=stamp;}else{ref=test;naive=stamp;}
                }
                assert(p.fresh==ref.fresh && p.old==ref.old && p.moved==ref.moved);
            }
            os<<tag<<','<<rep<<','<<policy<<','<<i<<','<<prior<<','<<blocked<<','<<p.moved<<','<<p.targets<<','<<p.phase<<','<<p.joint<<','<<p.calls<<','<<elapsed<<','<<filt<<','<<naive<<',';
            encode(os,p.fresh);os<<',';encode(os,p.old);os<<'\n';
        }
    }
};
int main(){
    ifstream in("instances.txt"); ofstream os("events.csv");
    os<<"case,rep,policy,i,prior,blocked,moved,targets,phase,joint,states,ns,filter_ns,naive_ns,fresh,old\n";
    Frame f;int frames=0;
    while(f.read(in)){
        for(auto name:{"free","iam","switch","early","frozen","serial","dual","exact"})f.run(name,os);
        frames++;
    }
    cerr<<frames<<" frames\n";return frames && os.good()?0:1;
}
