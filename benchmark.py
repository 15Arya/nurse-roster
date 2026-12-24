"""Compare my solver with OR-Tools. Takes about a minute. Needs: pip install ortools"""
import random
import statistics as st
import time

from roster.exact import Exact
from roster.model import problems, random_instance, soft_cost
from roster.repair import changes, repair
from roster.search import build

med = lambda v: f"{1000 * st.median(v):.1f} ms"

print("## Finding a valid roster (28 days, busy hospital)")
print("| Nurses | Cases with a roster | Mine found | My median time | OR-Tools median time |\n|---|---|---|---|---|")
for N in (15, 30, 50):
    mine, theirs, found, can = [], [], 0, 0
    for seed in range(20):
        inst = random_instance(N, 28, seed, 1.0)
        t = time.perf_counter(); e = Exact(inst); status = e.solve(10); t_exact = time.perf_counter() - t
        if status not in ("OPTIMAL", "FEASIBLE"):
            continue
        can += 1
        t = time.perf_counter(); r = build(inst, 5, seed, fair=False); t = time.perf_counter() - t
        if r and not problems(inst, r):
            found += 1; mine.append(t); theirs.append(t_exact)
    print(f"| {N} | {can} | {found} | {med(mine)} | {med(theirs)} |", flush=True)

print("\n## Repairing after a nurse is sick for 3 days")
print("| Nurses | Cases | Smallest repair found | Median changes | My median time | OR-Tools median time |\n|---|---|---|---|---|---|")
for N in (15, 30, 50):
    mine, theirs, same, n_ch, cases = [], [], 0, [], 0
    for seed in range(20):
        inst = random_instance(N, 28, seed, 0.95)
        old = build(inst, 2, seed, fair=False)
        if not old:
            continue
        rng = random.Random(seed); d = rng.randrange(1, 24); n = rng.randrange(N); sick = [d, d + 1, d + 2]
        t = time.perf_counter(); got = repair(inst, old, n, sick, 5); t = time.perf_counter() - t
        t2 = time.perf_counter(); e = Exact(got["inst"]); e.minimise_changes(old, n, sick)
        status = e.solve(10); t2 = time.perf_counter() - t2
        if status != "OPTIMAL":
            continue
        cases += 1; mine.append(t); theirs.append(t2)
        if got["roster"] and not problems(got["inst"], got["roster"]):
            same += len(got["changes"]) == len(changes(old, e.roster(), n, sick)); n_ch.append(len(got["changes"]))
    print(f"| {N} | {cases} | {same} | {st.median(n_ch):g} | {med(mine)} | {med(theirs)} |", flush=True)

print("\n## Fairness after 5 seconds (lower is better)")
print("| Nurses | First valid roster | Mine | OR-Tools | Proven lower limit |\n|---|---|---|---|---|")
for N in (15, 30, 50):
    inst = random_instance(N, 28, 1, 0.9)
    a, b = build(inst, 5, 1, fair=False), build(inst, 5, 1)
    e = Exact(inst); e.minimise_unfairness(); e.solve(5); x = e.roster()
    print(f"| {N} | {soft_cost(inst, a)} | {soft_cost(inst, b)} | {x and soft_cost(inst, x)} | {e.solver.BestObjectiveBound():.0f} |", flush=True)
