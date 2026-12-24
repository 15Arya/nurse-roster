"""Why is there no roster, and what is the smallest thing to change?"""
from copy import deepcopy

from ortools.sat.python import cp_model

from .exact import Exact

PART = {"M": "morning", "A": "afternoon", "E": "evening", "B": "surgery"}


def describe(name, inst):
    kind = name[0]
    if kind == "leave":
        days = sorted(d for n, d in inst.leave if n == name[1])
        return f"Nurse {name[1]} is on leave on day{'s' * (len(days) > 1)} {', '.join(map(str, days))}"
    if kind == "staff":
        want = inst.need["MAE".index(name[2])]
        return f"Day {name[1]} needs exactly {want} nurse{'s' * (want != 1)} in the {PART[name[2]]}"
    if kind == "surgery":
        return f"Day {name[1]} needs a surgical nurse for surgery"
    return {
        "mornings": "Nobody works two mornings in a row",
        "evening-morning": "Nobody works a morning straight after an evening",
        "after-surgery": "Nobody works a morning or afternoon the day after surgery",
        "rest": "Everybody rests at least once in any 6 days",
        "cap": f"Nobody works more than {inst.max_shifts} shifts in total",
    }[kind]


def _still_impossible(model, keep, seconds):
    model.m.ClearAssumptions()
    model.m.AddAssumptions([model.switch[k] for k in keep])
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.num_workers = 1       # needed to get a list of clashing rules
    status = solver.Solve(model.m)
    if status != cp_model.INFEASIBLE:
        return status == cp_model.UNKNOWN and None, None
    index = {model.switch[k].Index(): k for k in keep}
    core = {index[i] for i in solver.SufficientAssumptionsForInfeasibility() if i in index}
    return True, core


def explain(inst, seconds=5):
    """Returns a dict:
    possible     True, False, or None if it ran out of time
    reasons      a small set of rules that cannot all hold together
    minimal      True if dropping any one of them would remove this clash
    fixes        changes that would make a roster possible
    """
    first = Exact(inst)
    status = first.solve(seconds * 4)
    if status in ("OPTIMAL", "FEASIBLE"):
        return {"possible": True, "roster": first.roster()}
    if status != "INFEASIBLE":
        return {"possible": None}

    model = Exact(inst, optional_rules=True)
    keep, minimal = list(model.switch), True
    bad, core = _still_impossible(model, keep, seconds)
    if bad and core:
        keep = [k for k in keep if k in core]
    # try to drop rules one at a time; keep only those that matter
    for k in list(keep):
        if k not in keep:
            continue
        trial = [r for r in keep if r != k]
        bad, core = _still_impossible(model, trial, seconds)
        if bad:
            keep = [r for r in trial if r in core] if core else trial
        elif bad is None:
            minimal = False
    return {"possible": False, "reasons": [describe(k, inst) for k in keep],
            "minimal": minimal, "fixes": fixes(inst, seconds)}


def fixes(inst, seconds=5):
    out = []
    ok = lambda i: Exact(i).solve(seconds) in ("OPTIMAL", "FEASIBLE")

    for extra in range(1, 6):                       # let everyone work a little more
        t = deepcopy(inst)
        t.max_shifts += extra
        if ok(t):
            out.append(f"Raise the limit from {inst.max_shifts} to {t.max_shifts} shifts per nurse")
            break
    for extra in range(1, 6):                       # bring in extra nurses
        done = False
        for kind in ("general", "surgical"):
            t = deepcopy(inst)
            t.nurses += extra
            if kind == "surgical":                  # surgical nurses come first in the numbering
                t.surgical += extra
                move = lambda n: n + extra if n >= inst.surgical else n
                t.leave = {(move(n), d) for n, d in inst.leave}
            if ok(t):
                out.append(f"Bring in {extra} extra {kind} nurse{'s' * (extra > 1)}")
                done = True
                break
        if done:
            break
    for n in sorted({n for n, _ in inst.leave}):    # ask one nurse to move their leave
        t = deepcopy(inst)
        t.leave = {(k, d) for k, d in inst.leave if k != n}
        if len(out) < 5 and ok(t):
            out.append(f"Ask nurse {n} to move their leave")

    g = Exact(inst, allow_gaps=True)                # or run with the fewest empty places
    g.m.Minimize(sum(g.gaps.values()))
    if g.solve(seconds) in ("OPTIMAL", "FEASIBLE"):
        empty = [(d, s, g.solver.Value(v)) for (d, s), v in g.gaps.items() if g.solver.Value(v)]
        if empty:
            places = ", ".join(f"day {d} {PART[s]}" + (f" ({c})" if c > 1 else "") for d, s, c in empty)
            out.append("Run short-staffed: " + places)
    return out
