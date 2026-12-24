"""The same problem written for Google OR-Tools (CP-SAT).

Used for three things my own search cannot do: prove that no roster exists,
find out which rules clash, and give the true best answer to compare with.
"""
from ortools.sat.python import cp_model

from .model import LOAD, MAX_RUN

SHIFTS = "MAEBR"


class Exact:
    def __init__(self, inst, optional_rules=False, allow_gaps=False):
        """optional_rules: put a switch on every rule, so clashing ones can be found.
        allow_gaps: let places stay empty, and count them."""
        self.inst, self.m = inst, cp_model.CpModel()
        self.switch, self.gaps = {}, {}
        self.optional = optional_rules
        m, N, D = self.m, inst.nurses, inst.days
        x = self.x = {(n, d, s): m.NewBoolVar(f"x{n}_{d}_{s}")
                      for n in range(N) for d in range(D) for s in SHIFTS}
        for n in range(N):
            for d in range(D):
                m.AddExactlyOne(x[n, d, s] for s in SHIFTS)
                if n >= inst.surgical or d not in inst.surgery_days:
                    m.Add(x[n, d, "B"] == 0)
        for n, d in inst.leave:
            self.rule(m.Add(x[n, d, "R"] == 1), ("leave", n))
        for n in range(N):
            for d in range(1, D):
                y = lambda s, k=0: x[n, d - k, s]
                self.rule(m.Add(y("M", 1) + y("B", 1) + y("M") + y("B") <= 1), ("mornings",))
                self.rule(m.Add(y("E", 1) + y("M") + y("B") <= 1), ("evening-morning",))
                self.rule(m.Add(y("B", 1) + y("A") <= 1), ("after-surgery",))
            for d in range(D - MAX_RUN):
                self.rule(m.Add(sum(x[n, k, "R"] for k in range(d, d + MAX_RUN + 1)) >= 1), ("rest",))
            self.rule(m.Add(sum(LOAD[s] * x[n, d, s] for d in range(D) for s in "MAEB")
                            <= inst.max_shifts), ("cap",))
        for d in range(D):
            b = sum(x[n, d, "B"] for n in range(N))
            for s, want in zip("MAE", inst.need):
                have = sum(x[n, d, s] for n in range(N)) + (b if s in "MA" else 0)
                if allow_gaps:
                    gap = self.gaps[d, s] = m.NewIntVar(0, want, f"gap{d}{s}")
                    have = have + gap
                self.rule(m.Add(have == want), ("staff", d, s))
            if d in inst.surgery_days:
                if allow_gaps:
                    gap = self.gaps[d, "B"] = m.NewBoolVar(f"gap{d}B")
                    b = b + gap
                self.rule(m.Add(b >= 1), ("surgery", d))

    def rule(self, constraint, name):
        if self.optional:
            if name not in self.switch:
                self.switch[name] = self.m.NewBoolVar("rule " + repr(name))
            constraint.OnlyEnforceIf(self.switch[name])

    def solve(self, seconds=20, workers=8):
        s = cp_model.CpSolver()
        s.parameters.max_time_in_seconds = seconds
        s.parameters.num_workers = workers
        self.solver = s
        self.status = s.Solve(self.m)
        return s.StatusName(self.status)

    def roster(self):
        if self.status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return None
        return ["".join(next(s for s in SHIFTS if self.solver.Value(self.x[n, d, s]))
                        for d in range(self.inst.days)) for n in range(self.inst.nurses)]

    # ---- goals ----
    def minimise_changes(self, old, nurse, sick_days):
        x, cost = self.x, []
        for n, row in enumerate(old):
            for d, s in enumerate(row):
                if d < min(sick_days):
                    self.m.Add(x[n, d, s] == 1)
                elif not (n == nurse and d in sick_days):
                    cost.append(1 - x[n, d, s])
        self.m.Minimize(sum(cost))

    def minimise_unfairness(self):
        """The same soft cost as model.row_soft."""
        m, x, inst, total = self.m, self.x, self.inst, []
        square = lambda e, hi: self._square(e, hi)
        for n in range(inst.nurses):
            c = {s: sum(x[n, d, s] for d in range(inst.days)) for s in "MAEB"}
            mo, af, ev = c["M"] + c["B"], c["A"] + c["B"], c["E"]
            D = inst.days
            total += [square(mo - af, D), square(af - ev, D), square(ev - mo, D), 2 * square(ev, D)]
            wk = [1 - x[n, d, "R"] for d in range(D) if inst.weekend(d)]
            if wk:
                total.append(3 * square(sum(wk), len(wk)))
            for d in range(D):
                w = inst.wishes.get((n, d))
                if w:
                    total.append(10 * (x[n, d, w] + (x[n, d, "B"] if w in "MA" else 0)))
        m.Minimize(sum(total))

    def _square(self, expr, hi):
        v = self.m.NewIntVar(-hi, hi, "")
        sq = self.m.NewIntVar(0, hi * hi, "")
        self.m.Add(v == expr)
        self.m.AddMultiplicationEquality(sq, [v, v])
        return sq
