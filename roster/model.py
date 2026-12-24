"""The problem: who can work when, and the rules a roster must follow.

Shifts: M morning, A afternoon, E evening, R rest,
        B surgery (covers one morning and one afternoon place).

A roster is a list of strings, one per nurse, one letter per day.
"""
import json
import random
from dataclasses import dataclass, field

MORNING = "MB"          # shifts that start in the morning
LOAD = {"M": 1, "A": 1, "E": 1, "B": 2, "R": 0}
MAX_RUN = 5             # longest allowed run of working days


@dataclass
class Instance:
    nurses: int
    days: int
    surgical: int                       # nurses 0..surgical-1 can do surgery
    need: tuple                         # (morning, afternoon, evening) places per day
    surgery_days: set
    max_shifts: int
    leave: set = field(default_factory=set)     # {(nurse, day)}
    wishes: dict = field(default_factory=dict)  # {(nurse, day): shift they want to avoid}
    first_weekday: int = 0                      # 0 = Monday

    def weekend(self, day):
        return (day + self.first_weekday) % 7 >= 5

    def to_json(self):
        return {
            "nurses": self.nurses, "days": self.days, "surgical": self.surgical,
            "need": list(self.need), "surgery_days": sorted(self.surgery_days),
            "max_shifts": self.max_shifts, "leave": sorted(map(list, self.leave)),
            "wishes": [[n, d, s] for (n, d), s in sorted(self.wishes.items())],
            "first_weekday": self.first_weekday,
        }

    @staticmethod
    def from_json(o):
        inst = Instance(
            int(o["nurses"]), int(o["days"]), int(o["surgical"]),
            tuple(int(x) for x in o["need"]), set(o.get("surgery_days", [])),
            int(o["max_shifts"]), {tuple(x) for x in o.get("leave", [])},
            {(n, d): s for n, d, s in o.get("wishes", [])}, int(o.get("first_weekday", 0)))
        inst.validate()
        return inst

    def validate(self):
        if not (1 <= self.nurses <= 200 and 1 <= self.days <= 60):
            raise ValueError("nurses must be 1-200 and days 1-60")
        if not 0 <= self.surgical <= self.nurses:
            raise ValueError("surgical nurses must be between 0 and the number of nurses")
        if len(self.need) != 3 or min(self.need) < 0 or self.max_shifts < 0:
            raise ValueError("staffing numbers and max_shifts cannot be negative")
        cells = list(self.leave) + list(self.wishes)
        if any(not (0 <= n < self.nurses and 0 <= d < self.days) for n, d in cells):
            raise ValueError("a leave or wish is outside the roster")
        if any(not 0 <= d < self.days for d in self.surgery_days):
            raise ValueError("a surgery day is outside the roster")
        if any(s not in ("M", "A", "E") for s in self.wishes.values()):
            raise ValueError("a wish must name M, A or E")


def load(path):
    with open(path) as f:
        return Instance.from_json(json.load(f))


def bad_pair(before, after):
    """Why `after` cannot follow `before` on the next day, or None."""
    if before == "B" and after in "MAB":
        return "needs a break after surgery"
    if before in MORNING and after in MORNING:
        return "two mornings in a row"
    if before == "E" and after in MORNING:
        return "morning straight after an evening"
    return None


def problems(inst, roster):
    """Every broken rule in plain words. An empty list means the roster is valid.

    This is written separately from the solvers so it can check them.
    """
    out = []
    for n, row in enumerate(roster):
        for d, s in enumerate(row):
            if s not in LOAD:
                out.append(f"Nurse {n}, day {d}: unknown shift {s!r}")
            if (n, d) in inst.leave and s != "R":
                out.append(f"Nurse {n} is on leave on day {d}")
            if s == "B" and n >= inst.surgical:
                out.append(f"Nurse {n} is not a surgical nurse (day {d})")
            if s == "B" and d not in inst.surgery_days:
                out.append(f"Nurse {n} has a surgery shift on day {d}, which has no surgery")
            if d and bad_pair(row[d - 1], s):
                out.append(f"Nurse {n}, day {d}: {bad_pair(row[d - 1], s)}")
            if d >= MAX_RUN and "R" not in row[d - MAX_RUN:d + 1]:
                out.append(f"Nurse {n} works {MAX_RUN + 1} days in a row up to day {d}")
        load_ = sum(LOAD.get(s, 0) for s in row)
        if load_ > inst.max_shifts:
            out.append(f"Nurse {n} works {load_} shifts, more than {inst.max_shifts}")
    for d in range(inst.days):
        col = [row[d] for row in roster]
        b = col.count("B")
        have = (col.count("M") + b, col.count("A") + b, col.count("E"))
        for name, h, want in zip(("morning", "afternoon", "evening"), have, inst.need):
            if h != want:
                out.append(f"Day {d}: {h} nurses in the {name}, need {want}")
        if d in inst.surgery_days and b == 0:
            out.append(f"Day {d}: no nurse for surgery")
    return out


def row_soft(inst, n, row):
    """Unfairness of one nurse's row. Lower is better.

    Squares are used because the total number of nights and weekend shifts is
    fixed by the staffing, so the sum of squares is lowest when they are shared
    evenly.
    """
    m = row.count("M") + row.count("B")
    a = row.count("A") + row.count("B")
    e = row.count("E")
    mix = (m - a) ** 2 + (a - e) ** 2 + (e - m) ** 2
    weekend = sum(1 for d, s in enumerate(row) if s != "R" and inst.weekend(d))
    denied = sum(1 for d, s in enumerate(row)
                 if (n, d) in inst.wishes and (s == inst.wishes[n, d]
                                               or (s == "B" and inst.wishes[n, d] in "MA")))
    return mix + 2 * e * e + 3 * weekend * weekend + 10 * denied


def soft_cost(inst, roster):
    return sum(row_soft(inst, n, r) for n, r in enumerate(roster))


def random_instance(nurses, days, seed=0, tightness=0.75, leave_rate=0.06, wish_rate=0.05):
    """A random hospital. Higher tightness means fewer spare nurses. It may be impossible."""
    rng = random.Random(seed)
    surgical = max(2, nurses // 3)
    places = max(3, round(nurses * 5 / 7 * tightness))
    m = a = e = places // 3
    if places % 3 > 0:
        a += 1
    if places % 3 > 1:
        m += 1
    leave, wishes = set(), {}
    for n in range(nurses):
        for d in range(days):
            if rng.random() < leave_rate:
                leave.add((n, d))
            elif rng.random() < wish_rate:
                wishes[n, d] = rng.choice("MAE")
    surgery = {d for d in range(days) if d % 7 < 5 and rng.random() < 0.6}
    cap = max(3, round(days * 5 / 7) + 1)
    return Instance(nurses, days, surgical, (m, a, e), surgery, cap, leave, wishes)
