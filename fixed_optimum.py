"""Largest number of requests that each fixed case of Appendix A can admit.

All requests are known in advance, every channel is idle, and each packet must
arrive within the frame under the conflict rule of Eq. (1). This is the only
script that needs OR-Tools (pip install ortools, tested with version 9.15), so
reproduce.py does not run it. The expected output is in fixed_optimum.txt.
"""
from ortools.sat.python import cp_model

from fixed_cases import CASES, neighbors

for case, (n, channels, slots, _, requests) in CASES.items():
    model, adj = cp_model.CpModel(), neighbors(case)
    nodes, F, K, T = range(1, n + 1), range(len(requests)), range(channels), range(slots)
    arcs = [(u, v) for u in nodes for v in sorted(adj[u])]
    send = {(f, u, v, k, t): model.NewBoolVar('') for f in F for u, v in arcs for k in K for t in T}
    at = {(f, u, t): model.NewBoolVar('') for f in F for u in nodes for t in range(slots + 1)}
    admit = [model.NewBoolVar('') for _ in F]
    for f, (source, target) in enumerate(requests):
        for u in nodes:
            model.Add(at[f, u, 0] == int(u == source))
        model.Add(at[f, target, slots] == 1).OnlyEnforceIf(admit[f])
        for t in T:
            model.Add(sum(send[f, u, v, k, t] for u, v in arcs for k in K) <= admit[f])
            for u in nodes:
                leaving = sum(send[f, u, v, k, t] for v in adj[u] for k in K)
                entering = sum(send[f, v, u, k, t] for v in adj[u] for k in K)
                model.Add(leaving <= at[f, u, t])
                model.Add(at[f, u, t + 1] == at[f, u, t] - leaving + entering)
    for t in T:
        for u in nodes:       # one radio per node
            model.AddAtMostOne([send[f, a, b, k, t] for f in F for a, b in arcs if u in (a, b) for k in K])
        for k in K:           # no second sender next to an active receiver
            for u, v in arcs:
                for w in adj[v] - {u}:
                    model.AddAtMostOne([send[f, u, v, k, t] for f in F] +
                                       [send[f, w, z, k, t] for f in F for z in adj[w]])
    model.Maximize(sum(admit))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 600
    status = solver.StatusName(solver.Solve(model))
    print(f'{case} {status} admitted {solver.ObjectiveValue():.0f} upper bound {solver.BestObjectiveBound():.0f} '
          f'of {len(requests)}', flush=True)
