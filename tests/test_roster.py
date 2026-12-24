import itertools
import random
import unittest

from roster.model import Instance, problems, random_instance, soft_cost
from roster.repair import changes, repair
from roster.search import build

try:
    from roster.exact import Exact
    from roster.explain import explain
except ImportError:
    Exact = None


def tiny(**k):
    base = dict(nurses=4, days=3, surgical=1, need=(1, 1, 1), surgery_days={0}, max_shifts=3)
    return Instance(**{**base, **k})


class Rules(unittest.TestCase):
    good = ["BRM", "EAR", "RMA", "REE"]

    def test_good_roster(self):
        self.assertEqual(problems(tiny(), self.good), [])

    def test_each_rule_is_caught(self):
        def has(text, inst, roster):
            self.assertTrue(any(text in p for p in problems(inst, roster)), text)
        has("on leave", tiny(leave={(1, 0)}), self.good)
        has("two mornings", tiny(), ["MMR", "RRR", "RRR", "RRR"])
        has("after an evening", tiny(), ["EMR", "RRR", "RRR", "RRR"])
        has("after surgery", tiny(), ["BAR", "RRR", "RRR", "RRR"])
        has("not a surgical", tiny(), ["RRR", "BRR", "RRR", "RRR"])
        has("no nurse for surgery", tiny(), ["MRR", "ARR", "ERR", "RRR"])
        has("more than", tiny(max_shifts=1), self.good)
        has("days in a row", tiny(days=6, max_shifts=9), ["AAAAAA"] + ["RRRRRR"] * 3)
        has("in the evening", tiny(), ["BRM", "RAR", "RMA", "REE"])

    def test_bad_input(self):
        for k in ({"surgical": 9}, {"leave": {(7, 0)}}, {"need": (1, -1, 1)}, {"surgery_days": {5}}):
            with self.assertRaises(ValueError):
                tiny(**k).validate()


class Solver(unittest.TestCase):
    def test_rosters_are_valid_and_fairer(self):
        for seed in range(6):
            inst = random_instance(14, 14, seed, 0.9)
            quick, fair = build(inst, 1, seed, fair=False), build(inst, 0.8, seed)
            self.assertEqual(problems(inst, quick), [])
            self.assertEqual(problems(inst, fair), [])
            self.assertLess(soft_cost(inst, fair), soft_cost(inst, quick))

    def test_no_surgical_nurse(self):
        self.assertIsNone(build(tiny(surgical=0), 0.2))


class Repair(unittest.TestCase):
    def test_smallest_by_brute_force(self):
        """Compare with trying every possible roster of a tiny hospital."""
        inst = tiny(days=2, surgery_days=set(), max_shifts=2)
        all_rows = ["".join(r) for r in itertools.product("MAER", repeat=2)]
        valid = [list(r) for r in itertools.product(all_rows, repeat=4) if not problems(inst, r)]
        self.assertGreater(len(valid), 10)
        for old in random.Random(1).sample(valid, 10):
            for nurse, day in ((0, 0), (1, 1), (3, 0)):
                options = [len(changes(old, r, nurse, [day])) for r in valid
                           if r[nurse][day] == "R" and all(r[n][:day] == old[n][:day] for n in range(4))]
                got = repair(inst, old, nurse, [day], 1)
                if options:
                    self.assertTrue(got["smallest"])
                    self.assertEqual(len(got["changes"]), min(options))
                    self.assertEqual(problems(got["inst"], got["roster"]), [])

    @unittest.skipUnless(Exact, "needs ortools")
    def test_smallest_against_exact(self):
        for seed in range(6):
            inst = random_instance(16, 14, seed, 0.95)
            old = build(inst, 1, seed, fair=False)
            sick = [4, 5]
            got = repair(inst, old, seed, sick, 3)
            e = Exact(got["inst"])
            e.minimise_changes(old, seed, sick)
            self.assertEqual(e.solve(10), "OPTIMAL")
            self.assertEqual(len(got["changes"]), len(changes(old, e.roster(), seed, sick)))
            self.assertEqual([r[:4] for r in got["roster"]], [r[:4] for r in old])


@unittest.skipUnless(Exact, "needs ortools")
class Explain(unittest.TestCase):
    def test_leave_blocks_surgery(self):
        inst = Instance(6, 7, 2, (2, 1, 1), {2}, 5, {(0, 2), (1, 2)})
        got = explain(inst, 3)
        self.assertFalse(got["possible"])
        self.assertEqual(len(got["reasons"]), 3)
        self.assertIn("Ask nurse 0 to move their leave", got["fixes"])

    def test_possible(self):
        self.assertTrue(explain(tiny(), 3)["possible"])


if __name__ == "__main__":
    unittest.main()
