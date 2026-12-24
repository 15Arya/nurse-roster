"""My own solver: local search that always keeps every day fully staffed.

Each move changes one day only and never changes how many places are filled:
  swap   two nurses exchange shifts
  join   a morning and an afternoon nurse become one surgery nurse and one resting nurse
  split  the reverse of join

So the only rules that can be broken are the ones about a single nurse. The
search counts those broken rules and works them down to zero, then keeps going
to make the roster fairer. The same engine repairs a roster: it is simply told
that every changed shift costs something.
"""
import math
import random
import time

from .model import LOAD, MAX_RUN, MORNING, row_soft

BAD_PAIRS = {(x, y) for x in "MAEB" for y in "MAEB"
             if (x == "B" and y in "MAB") or (x in MORNING and y in MORNING)
             or (x == "E" and y in MORNING)}


class Search:
    def __init__(self, inst, seed=0, original=None, first_day=0):
        self.inst = inst
        self.rng = random.Random(seed)
        self.original = original            # roster to stay close to (repair mode)
        self.first_day = first_day          # earlier days are already worked: do not touch
        self.memo = {}

    # ---- scoring one nurse ----
    def score(self, n, row):
        """(broken rules, unfairness, changed shifts) for nurse n with this row."""
        key = (n, "".join(row))
        got = self.memo.get(key)
        if got is None:
            if len(self.memo) > 400_000:
                self.memo.clear()
            got = self.memo[key] = self._score(n, key[1])
        return got

    def _score(self, n, row):
        inst, broken, run = self.inst, 0, 0
        before = "R"
        for d, s in enumerate(row):
            if s == "R":
                run = 0
            else:
                run += 1
                broken += (n, d) in inst.leave
                broken += (before, s) in BAD_PAIRS
                broken += run > MAX_RUN
            before = s
        broken += max(0, sum(LOAD[s] for s in row) - inst.max_shifts)
        changed = 0
        if self.original is not None:
            changed = sum(x != y for x, y in zip(row, self.original[n]))
        return broken, row_soft(inst, n, row), changed

    # ---- starting point ----
    def start(self):
        """Fill each day, giving places to nurses who can take them and have worked least."""
        inst, rng = self.inst, self.rng
        rows = [["R"] * inst.days for _ in range(inst.nurses)]
        load = [0] * inst.nurses
        m, a, e = inst.need
        for d in range(inst.days):
            surgery = d in inst.surgery_days
            if surgery and (min(m, a) < 1 or inst.surgical < 1):
                return None
            todo = ["B"] * surgery + ["M"] * (m - surgery) + ["E"] * e + ["A"] * (a - surgery)
            if len(todo) > inst.nurses:
                return None
            free = set(range(inst.nurses))
            for s in todo:
                def cost(n):
                    before = rows[n][d - 1] if d else "R"
                    tired = d >= MAX_RUN and "R" not in rows[n][d - MAX_RUN:d]
                    return (((n, d) in inst.leave) + ((before, s) in BAD_PAIRS) + tired,
                            load[n], rng.random())
                pool = [n for n in free if s != "B" or n < inst.surgical]
                n = min(pool, key=cost)
                rows[n][d] = s
                load[n] += LOAD[s]
                free.remove(n)
        return rows

    # ---- moves ----
    def propose(self, rows, focus):
        """Return (day, u, new shift for u, v, new shift for v) or None."""
        inst, rng = self.inst, self.rng
        d = rng.randrange(self.first_day, inst.days)
        u = focus if focus is not None else rng.randrange(inst.nurses)
        v = rng.randrange(inst.nurses)
        if u == v:
            return None
        su, sv = rows[u][d], rows[v][d]
        if d in inst.surgery_days and rng.random() < 0.25:
            if {su, sv} == {"M", "A"}:
                if u >= inst.surgical:
                    u, v = v, u
                return (d, u, "B", v, "R") if u < inst.surgical else None
            if {su, sv} == {"B", "R"} and sum(r[d] == "B" for r in rows) > 1:
                return (d, u, "M", v, "A") if rng.random() < 0.5 else (d, u, "A", v, "M")
        if su == sv or (su == "B" and v >= inst.surgical) or (sv == "B" and u >= inst.surgical):
            return None
        return d, u, sv, v, su

    def run(self, rows, weights, seconds, hot, cold, stop_when_valid=False):
        """Simulated annealing. weights = cost of (broken rule, unfairness, change).

        Returns (best valid roster or None, its cost, fewest broken rules seen).
        """
        rng, score, inst = self.rng, self.score, self.inst
        wb, ws, wc = weights
        parts = [score(n, r) for n, r in enumerate(rows)]
        cost = lambda p: wb * p[0] + ws * p[1] + wc * p[2]
        now = sum(map(cost, parts))
        broken = sum(p[0] for p in parts)
        best, best_cost, fewest = None, math.inf, broken
        if broken == 0:
            best, best_cost = ["".join(r) for r in rows], now
            if stop_when_valid:
                return best, best_cost, 0
        begin, temp, step = time.perf_counter(), hot, 0
        blamed = [n for n, p in enumerate(parts) if p[0]]
        while True:
            step += 1
            if step & 127 == 0:
                part = (time.perf_counter() - begin) / seconds
                if part >= 1:
                    break
                temp = hot * (cold / hot) ** part
                blamed = [n for n, p in enumerate(parts) if p[0] or (wc and p[2])]
            focus = rng.choice(blamed) if blamed and rng.random() < 0.6 else None
            move = self.propose(rows, focus)
            if move is None:
                continue
            d, u, nu, v, nv = move
            ou, ov = rows[u][d], rows[v][d]
            rows[u][d], rows[v][d] = nu, nv
            pu, pv = score(u, rows[u]), score(v, rows[v])
            delta = cost(pu) + cost(pv) - cost(parts[u]) - cost(parts[v])
            if delta <= 0 or rng.random() < math.exp(-delta / temp):
                broken += pu[0] + pv[0] - parts[u][0] - parts[v][0]
                parts[u], parts[v] = pu, pv
                now += delta
                fewest = min(fewest, broken)
                if broken == 0 and now < best_cost - 1e-9:
                    best, best_cost = ["".join(r) for r in rows], now
                    if stop_when_valid:
                        break
            else:
                rows[u][d], rows[v][d] = ou, ov
        return best, best_cost, fewest


def build(inst, seconds=5.0, seed=0, fair=True):
    """Find a valid roster, then use the remaining time to make it fairer.

    Returns None if none was found. That is not a proof that none exists:
    use explain.explain() for that.
    """
    end = time.perf_counter() + seconds
    found, tries = None, 0
    while found is None:
        left = end - time.perf_counter()
        if left <= 0.02:
            return None
        s = Search(inst, seed + 1000 * tries)
        rows = s.start()
        if rows is None:
            return None
        slice_ = min(left, 0.5 * 2 ** tries)
        found, _, _ = s.run(rows, (1.0, 0.0, 0.0), slice_, 0.6, 0.12, stop_when_valid=True)
        tries += 1
    left = end - time.perf_counter()
    if fair and left > 0.05:
        better, _, _ = s.run([list(r) for r in found], (60.0, 1.0, 0.0), left, 25.0, 0.8)
        found = better or found
    return found
