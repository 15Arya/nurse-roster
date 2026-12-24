"""Sick calls: cover the gap while changing as few other shifts as possible.

The search tries 0 changes, then 1, then 2 and so on. At every step it picks one
thing that is wrong (an empty place, an extra nurse, or a broken rule) and tries
every single change that could help with it. Any valid repair has to contain one
of those changes, so nothing is missed: the first answer found is the smallest.

If that takes too long, the annealing search in search.py gives a good answer
without the guarantee.
"""
import time
from copy import deepcopy

from .model import LOAD, MAX_RUN
from .search import BAD_PAIRS, Search

COVERS = {"M": (1, 0, 0), "A": (0, 1, 0), "E": (0, 0, 1), "B": (1, 1, 0), "R": (0, 0, 0)}


class OutOfTime(Exception):
    pass


class Deepening:
    def __init__(self, inst, roster, first_day, fixed, deadline):
        self.inst, self.first_day, self.deadline = inst, first_day, deadline
        self.rows = [list(r) for r in roster]
        self.locked = set(fixed)                    # cells that may not change (again)
        self.off = [[-w for w in inst.need] for _ in range(inst.days)]  # have - need
        self.ops = [0] * inst.days                  # nurses in surgery
        for row in self.rows:
            for d, s in enumerate(row):
                self._count(d, s, 1)
        self.wrong = {n: c for n in range(inst.nurses) if (c := self._clash(n)) is not None}
        self.nodes = 0

    def _count(self, d, s, sign):
        for i, c in enumerate(COVERS[s]):
            self.off[d][i] += sign * c
        self.ops[d] += sign * (s == "B")

    def _clash(self, n):
        """Days of the first broken rule for nurse n; one of them must change."""
        row, run = self.rows[n], 0
        for d, s in enumerate(row):
            run = 0 if s == "R" else run + 1
            if s != "R" and (n, d) in self.inst.leave:
                return [d]
            if d and (row[d - 1], s) in BAD_PAIRS:
                return [d - 1, d]
            if run > MAX_RUN:
                return list(range(d - MAX_RUN, d + 1))
        if sum(LOAD[s] for s in row) > self.inst.max_shifts:
            return [d for d, s in enumerate(row) if s != "R"]
        return None

    def _at_least(self):
        """A number of changes that is certainly still needed."""
        days = 0
        for d in range(self.first_day, self.inst.days):
            short = max(map(abs, self.off[d]))
            days += max(short, d in self.inst.surgery_days and self.ops[d] == 0)
        return max(days, len(self.wrong))

    def _options(self):
        """All single changes that could help with one chosen problem."""
        inst, rows = self.inst, self.rows
        best = None
        for n, days in self.wrong.items():
            opts = [(n, d, s) for d in days if d >= self.first_day and (n, d) not in self.locked
                    for s in "RMAEB" if s != rows[n][d] and self._allowed(n, d, s)]
            if best is None or len(opts) < len(best):
                best = opts
        for d in range(self.first_day, inst.days):
            tests = []
            for i, x in enumerate(self.off[d]):
                if x < 0:
                    tests.append(lambda old, new, i=i: COVERS[new][i] > COVERS[old][i])
                elif x > 0:
                    tests.append(lambda old, new, i=i: COVERS[new][i] < COVERS[old][i])
            if d in inst.surgery_days and self.ops[d] == 0:
                tests.append(lambda old, new: new == "B")
            for test in tests:
                opts = [(n, d, s) for n in range(inst.nurses) if (n, d) not in self.locked
                        for s in "RMAEB" if test(rows[n][d], s) and self._allowed(n, d, s)]
                if best is None or len(opts) < len(best):
                    best = opts
        return best

    def _allowed(self, n, d, s):
        if s != "R" and (n, d) in self.inst.leave:
            return False
        return s != "B" or (n < self.inst.surgical and d in self.inst.surgery_days)

    def _put(self, n, d, s):
        self._count(d, self.rows[n][d], -1)
        self._count(d, s, 1)
        self.rows[n][d] = s
        clash = self._clash(n)
        if clash is None:
            self.wrong.pop(n, None)
        else:
            self.wrong[n] = clash

    def search(self, left):
        """Can it be repaired with at most `left` more changes?"""
        self.nodes += 1
        if self.nodes & 255 == 0 and time.perf_counter() > self.deadline:
            raise OutOfTime
        need = self._at_least()
        if need == 0:
            return True
        if need > left:
            return False
        for n, d, s in self._options():
            old = self.rows[n][d]
            self._put(n, d, s)
            self.locked.add((n, d))
            if self.search(left - 1):
                return True
            self.locked.discard((n, d))
            self._put(n, d, old)
        return False


def changes(old, new, nurse=None, sick_days=()):
    """[(nurse, day, old shift, new shift)], leaving out the sick days themselves."""
    return [(n, d, x, y) for n, (r, q) in enumerate(zip(old, new))
            for d, (x, y) in enumerate(zip(r, q))
            if x != y and not (n == nurse and d in sick_days)]


def repair(inst, roster, nurse, sick_days, seconds=5.0, seed=0):
    """Returns a dict: inst (with the new leave), roster (or None), changes,
    and smallest (True if no repair with fewer changes exists).

    Days before the first sick day have already been worked and are kept.
    """
    sick = sorted(set(sick_days))
    if not sick or not 0 <= nurse < inst.nurses or sick[0] < 0 or sick[-1] >= inst.days:
        raise ValueError("choose a nurse and days inside the roster")
    new = deepcopy(inst)
    new.leave |= {(nurse, d) for d in sick}
    begin = [list(r) for r in roster]
    for d in sick:
        begin[nurse][d] = "R"
    fixed = {(nurse, d) for d in sick}

    deadline = time.perf_counter() + seconds * 0.7
    try:
        for k in range(0, inst.nurses * inst.days):
            s = Deepening(new, begin, sick[0], fixed, deadline)
            if s.search(k):
                got = ["".join(r) for r in s.rows]
                return dict(inst=new, roster=got, smallest=True,
                            changes=changes(roster, got, nurse, sick))
    except OutOfTime:
        pass

    best = None
    for i in range(3):
        s = Search(new, seed + i, original=["".join(r) for r in begin], first_day=sick[0])
        got, _, _ = s.run([list(r) for r in roster], (8.0, 0.0, 1.5), seconds * 0.1, 2.0, 0.15)
        if got:
            diff = changes(roster, got, nurse, sick)
            if best is None or len(diff) < len(best["changes"]):
                best = dict(inst=new, roster=got, smallest=False, changes=diff)
    return best or dict(inst=new, roster=None, changes=None, smallest=False)
