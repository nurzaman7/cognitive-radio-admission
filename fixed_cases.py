"""The four fixed cases of the earlier study (Appendix A of the paper).

1. Checks the schedules recorded in recorded_schedules.csv. A record passes if
   its hops form a simple path from source to destination in strictly increasing
   slots. A record that fails is tested again as a route that may continue in the
   next frame. All pairs of hops are then tested with the conflict rule, Eq. (1).
2. Runs the eight policies of scheduler.cpp on the same graphs and requests with
   every channel idle, in the recorded order and in other orders (all 24 orders
   of the four requests, or 1,000 random orders of the ten requests).

Standard library only. Run: python3 fixed_cases.py [path to compiled scheduler]
"""
import collections
import csv
import itertools
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SIX = [(1, 2), (1, 3), (2, 3), (2, 4), (2, 5), (3, 5), (3, 6), (4, 5)]
TWELVE = [(1, 2), (1, 3), (1, 4), (2, 4), (2, 5), (2, 6), (3, 4), (3, 8), (3, 10), (4, 7), (4, 8),
          (5, 6), (5, 9), (5, 12), (7, 9), (8, 11)]
# case: nodes, channels, slots, links, requests in the recorded order
CASES = {
    'I': (6, 2, 5, SIX, [(3, 4), (2, 6), (6, 4), (1, 5)]),
    'II': (6, 2, 5, SIX, [(4, 6), (6, 4), (1, 5), (6, 1)]),
    'III': (12, 3, 10, TWELVE, [(6, 10), (11, 6), (10, 12), (1, 7), (7, 1), (9, 8), (12, 4), (3, 5), (2, 1), (4, 11)]),
    'IV': (12, 3, 10, TWELVE, [(10, 12), (12, 10), (6, 11), (9, 10), (2, 11), (8, 6), (5, 10), (9, 11), (3, 12), (6, 8)]),
}
METHODS = ('ILP', 'JRCA', 'STG')
POLICIES = ('free', 'iam', 'switch', 'early', 'frozen', 'serial', 'dual', 'exact')
RANDOM_ORDERS = 1000


def neighbors(case):
    adj = collections.defaultdict(set)
    for u, v in CASES[case][3]:
        adj[u].add(v)
        adj[v].add(u)
    return adj


def route(hops, source, target, adj):
    """Follow the hops from the source. Return the slots in route order, or None."""
    left, at, seen, slots = list(hops), source, {source}, []
    while at != target:
        step = [h for h in left if h[1] == at and h[2] in adj[at] and h[2] not in seen]
        if len(step) != 1:
            return None
        left.remove(step[0])
        slots.append(step[0][0])
        at = step[0][2]
        seen.add(at)
    return None if left else slots


def conflict(x, y, adj):
    (t, u, v, k), (s, w, z, l) = x, y
    return t == s and (bool({u, v} & {w, z}) or (k == l and (z in adj[u] or v in adj[w])))


def check_records():
    records = collections.defaultdict(lambda: collections.defaultdict(list))
    with (ROOT / 'recorded_schedules.csv').open() as f:
        for r in csv.DictReader(f):
            records[r['case'], r['method']][int(r['flow'])].append(
                tuple(int(r[c]) for c in ('slot', 'sender', 'receiver', 'channel')))
    print('RECORDED SCHEDULES', sum(len(h) for d in records.values() for h in d.values()), 'hops')
    for case in CASES:
        adj, requests = neighbors(case), CASES[case][4]
        for method in METHODS:
            flows = records[case, method]
            good, later, broken = [], [], []
            for i, hops in sorted(flows.items()):
                slots = route(hops, *requests[i - 1], adj)
                if slots is None:
                    broken.append(i)
                elif all(a < b for a, b in zip(slots, slots[1:])):
                    good.append(i)
                else:
                    assert sum(b <= a for a, b in zip(slots, slots[1:])) == 1   # one wrap, two frames
                    later.append(i)
            clash = [(i, j, x[0]) for i, j in itertools.combinations(sorted(flows), 2)
                     for x in flows[i] for y in flows[j] if conflict(x, y, adj)]
            usable = next(size for size in range(len(good), -1, -1)
                          if any(not any(i in pick and j in pick for i, j, _ in clash)
                                 for pick in itertools.combinations(good, size)))
            print(f'{case:>3} {method:<4} recorded {len(flows):>2}  single-frame routes {len(good):>2}  '
                  f'route ends in next frame {later}  incomplete {broken}  conflicts (flow, flow, slot) {clash}  '
                  f'feasible together {usable}')


def write_frames(path):
    with path.open('w') as f:
        for case, (n, channels, slots, links, requests) in CASES.items():
            if len(requests) <= 4:
                orders = [list(p) for p in itertools.permutations(requests)]
            else:
                rng = random.Random('order:' + case)
                orders = [rng.sample(requests, len(requests)) for _ in range(RANDOM_ORDERS)]
            adj = neighbors(case)
            for rep, order in enumerate([requests] + orders):
                print(case, rep, n, channels, slots, len(order), file=f)
                for u in range(1, n + 1):
                    print(sum(1 << (v - 1) for v in adj[u]), 0, 0, file=f)
                for _ in range(slots):
                    print(*[(1 << channels) - 1] * n, file=f)
                for s, d in order:
                    print(s - 1, d - 1, file=f)


def run_policies(scheduler):
    count, reps = collections.Counter(), collections.defaultdict(set)
    with tempfile.TemporaryDirectory() as tmp:
        write_frames(Path(tmp) / 'instances.txt')
        subprocess.run([str(Path(scheduler).resolve())], cwd=tmp, check=True, stderr=subprocess.DEVNULL)
        with (Path(tmp) / 'events.csv').open() as f:
            for r in csv.DictReader(f):
                key = r['case'], int(r['rep']), r['policy']
                reps[r['case']].add(int(r['rep']))
                # A repair logged for Frozen is a trial and is never applied.
                count[key] += bool(r['fresh']) and not (r['policy'] == 'frozen' and r['blocked'] == '1')
    print('\nPOLICIES WITH EVERY CHANNEL IDLE')
    for case in CASES:
        print(f'{case:>3} recorded order  ', *(f'{p} {count[case, 0, p]}' for p in POLICIES), sep='  ')
        rest = sorted(reps[case] - {0})
        for p in POLICIES:
            v = [count[case, i, p] for i in rest]
            print(f'      {len(rest)} orders  {p:<6} mean {sum(v) / len(v):.2f}  range {min(v)} to {max(v)}  '
                  f'at the maximum {sum(x == max(v) for x in v)}')


if __name__ == '__main__':
    check_records()
    run_policies(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'scheduler')
