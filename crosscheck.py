"""Second check of every decision on every frame, written apart from validate.py.

validate.py enumerates paths and can therefore only cover the six-node frames
exhaustively. This script decides the one-change question for frames of any
size by a layered forward search over the positions of two packets, so it can
re-decide all blocked decisions of the main settings as well.

For every frame and policy it replays events.csv and
  1. rechecks each committed path (links, idle channels, slot order, no repeated
     node) and the whole schedule for conflicts after each event;
  2. recomputes whether a direct insertion exists;
  3. for blocked decisions of the repair policies, recomputes the candidate set
     by testing each earlier reservation on its own (no set propagation);
  4. recomputes whether any single-reservation change admits the request and
     compares the answer with the logged decision of Joint repair and of the
     fixed-history trials on Frozen.
It shares no code with the scheduler or with validate.py. Standard library only.
Run: python3 crosscheck.py [workers]   (writes nothing; prints the totals)
"""
import collections
import csv
import itertools
import sys
from multiprocessing import Pool

POLICIES = ['free', 'iam', 'switch', 'early', 'frozen', 'serial', 'dual', 'exact']
EXACT_ROUTE = ('early', 'frozen', 'serial', 'dual', 'exact')   # direct rule finds a path whenever one exists
REPAIR = ('frozen', 'serial', 'dual', 'exact')                 # log a candidate set on a blocked decision
COMPLETE = ('frozen', 'exact')                                 # run the full algorithm (Frozen only as a trial)


def read_frames():
    with open('instances.txt') as f:
        it = iter(f)
        for line in it:
            tag, rep, n, K, T, M = line.split()
            n, K, T, M = int(n), int(K), int(T), int(M)
            adj = []
            for _ in range(n):
                mask = int(next(it).split()[0])
                adj.append(frozenset(v for v in range(n) if mask >> v & 1))
            masks = [[int(x) for x in next(it).split()] for _ in range(T)]
            req = [tuple(int(x) for x in next(it).split()) for _ in range(M)]
            yield dict(tag=tag, rep=int(rep), n=n, K=K, T=T, M=M, adj=adj, masks=masks, req=req)


def decode(text):
    return [tuple(int(x) for x in item.split('.')) for item in text.split('|') if item]


def conflict(e, f, adj):
    """Eq. (1): shared radio, or same channel with a transmitter next to the other receiver."""
    u, v, k = e
    w, z, l = f
    if u == w or u == z or v == w or v == z:
        return True
    return k == l and (z in adj[u] or v in adj[w])


class Frame:
    def __init__(self, fr):
        self.__dict__.update(fr)
        self.out = [[[(v, k) for v in sorted(self.adj[u]) for k in range(self.K)
                      if (self.masks[t][u] & self.masks[t][v]) >> k & 1]
                     for u in range(self.n)] for t in range(self.T)]

    def path_error(self, path, request):
        s, d = request
        pos, last, seen = s, -1, {s}
        if not path:
            return 'empty path'
        for t, u, v, k in path:
            if not last < t < self.T:
                return 'slot order'
            if u != pos or v not in self.adj[u]:
                return 'not a chain of links'
            if not (0 <= k < self.K and (self.masks[t][u] & self.masks[t][v]) >> k & 1):
                return 'channel busy at an endpoint'
            if v in seen:
                return 'node repeated'
            seen.add(v)
            pos, last = v, t
        return None if pos == d else 'wrong destination'

    def conflict_free(self, S):
        slots = collections.defaultdict(list)
        for p in S.values():
            for t, u, v, k in p:
                slots[t].append((u, v, k))
        return not any(conflict(e, f, self.adj) for lst in slots.values() for e, f in itertools.combinations(lst, 2))

    def blockers(self, S):
        slots = collections.defaultdict(list)
        for i, p in S.items():
            for t, u, v, k in p:
                slots[t].append((i, (u, v, k)))
        cache = {}

        def owners(t, u, v, k):
            key = (t, u, v, k)
            if key not in cache:
                cache[key] = frozenset(i for i, f in slots[t] if conflict((u, v, k), f, self.adj))
            return cache[key]
        return owners

    def reach(self, src, dst, owners, allow=frozenset()):
        cur = {src}
        for t in range(self.T):
            new = set(cur)
            for u in cur:
                for v, k in self.out[t][u]:
                    if v not in new and owners(t, u, v, k) <= allow:
                        new.add(v)
            cur = new
        return dst in cur

    def pair_exists(self, q, other, j, owners):
        """Is there a path for q and a new path for request j that fit together and with the rest?"""
        allow = frozenset([j])
        T, n = self.T, self.n
        free = [[[(v, k) for v, k in self.out[t][u] if owners(t, u, v, k) <= allow] for u in range(n)] for t in range(T)]

        def back(dst):
            ok = [None] * (T + 1)
            ok[T] = {dst}
            for t in range(T - 1, -1, -1):
                ok[t] = set(ok[t + 1]) | {u for u in range(n) if any(v in ok[t + 1] for v, k in free[t][u])}
            return ok
        (sq, dq), (sj, dj) = q, other
        Bq, Bj = back(dq), back(dj)
        if sq not in Bq[0] or sj not in Bj[0]:
            return False
        states = {(sq, sj)}
        for t in range(T):
            new = set()
            for a, b in states:
                qa = [(a, None)] + ([(v, (a, v, k)) for v, k in free[t][a]] if a != dq else [])
                ja = [(b, None)] + ([(v, (b, v, k)) for v, k in free[t][b]] if b != dj else [])
                qa = [x for x in qa if x[0] in Bq[t + 1]]
                ja = [x for x in ja if x[0] in Bj[t + 1]]
                for a2, e in qa:
                    for b2, f in ja:
                        if e is None or f is None or not conflict(e, f, self.adj):
                            new.add((a2, b2))
            states = new
        return (dq, dj) in states


def check(job):
    fr, rows = job
    F = Frame(fr)
    c = collections.Counter(frames=1)
    bad = []
    main = F.tag != 'tiny'
    for pol in POLICIES:
        S = {}
        for i, r in enumerate(rows[pol]):
            where = (F.tag, F.rep, pol, i)
            if int(r['i']) != i or int(r['prior']) != len(S):
                bad.append(where + ('bookkeeping',))
            blocked, moved = int(r['blocked']), int(r['moved'])
            fresh, old = decode(r['fresh']), decode(r['old'])
            q = F.req[i]
            owners = F.blockers(S)
            c['decisions'] += 1
            if pol in EXACT_ROUTE:
                c['direct_insertion_checks'] += 1
                if F.reach(q[0], q[1], owners) == bool(blocked):
                    bad.append(where + ('direct insertion',))
            if pol in REPAIR and blocked:
                cands = [j for j in S if F.reach(q[0], q[1], owners, frozenset([j]))]
                c['candidate_set_checks'] += 1
                c['candidate_set_checks_main'] += main
                if sum(1 << j for j in cands) != int(r['targets']):
                    bad.append(where + ('candidate set',))
                repairable = any(F.pair_exists(q, F.req[j], j, owners) for j in cands)
                if pol in COMPLETE:
                    c['one_change_decisions'] += 1
                    c['one_change_decisions_main'] += main
                    c['one_change_rejections'] += not fresh
                    if bool(fresh) != repairable:
                        bad.append(where + ('one-change decision',))
                elif fresh and not repairable:
                    bad.append(where + ('accepted without a feasible change',))
                elif repairable and not fresh:
                    c['missed_by_' + pol] += main
            if not fresh:
                continue
            err = F.path_error(fresh, q) or (moved >= 0 and (F.path_error(old, F.req[moved]) or (moved not in S and 'unknown reservation')))
            if err:
                bad.append(where + ('path: ' + str(err),))
                continue
            trial = dict(S)
            if moved >= 0:
                trial[moved] = old
            trial[i] = fresh
            if not F.conflict_free(trial):
                bad.append(where + ('conflict in schedule',))
            if pol == 'frozen' and blocked:
                c['trial_repairs'] += 1      # fixed-history trial, never applied
                continue
            S = trial
            c['committed_admissions'] += 1
            c['committed_changes'] += moved >= 0
    return c, bad


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    events = collections.defaultdict(lambda: collections.defaultdict(list))
    with open('events.csv') as f:
        for r in csv.DictReader(f):
            events[(r['case'], int(r['rep']))][r['policy']].append(r)
    jobs = [(fr, dict(events[(fr['tag'], fr['rep'])])) for fr in read_frames()]
    total, bad = collections.Counter(), []
    with Pool(workers) as pool:
        for c, b in pool.imap_unordered(check, jobs, chunksize=8):
            total.update(c)
            bad += b
    for k in ['frames', 'decisions', 'committed_admissions', 'committed_changes', 'trial_repairs',
              'direct_insertion_checks', 'candidate_set_checks', 'candidate_set_checks_main',
              'one_change_decisions', 'one_change_decisions_main', 'one_change_rejections',
              'missed_by_serial', 'missed_by_dual']:
        print(k, total[k])
    print('disagreements', len(bad))
    for b in bad[:20]:
        print('  ', b)
    if bad:
        raise SystemExit(1)
    print('All checks passed.')


if __name__ == '__main__':
    main()
