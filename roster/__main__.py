"""Command line: python -m roster build|check|repair|explain|web"""
import argparse
import json
import sys

from .model import load, problems, random_instance, soft_cost


def show(inst, roster, marks=()):
    print("nurse   " + "".join(f"{d % 100:>3}" for d in range(inst.days)))
    for n, row in enumerate(roster):
        tag = "*" if n < inst.surgical else " "
        cells = "".join(f"{'[' if (n, d) in marks else ' '}{s if s != 'R' else '.'}"
                        f"{']' if (n, d) in marks else ' '}" for d, s in enumerate(row))
        print(f"{n:>4} {tag}  {cells}")
    print("* surgical nurse   M morning  A afternoon  E evening  B surgery  . rest")


def main():
    p = argparse.ArgumentParser(prog="roster")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("random", help="make a random hospital")
    c.add_argument("out"); c.add_argument("--nurses", type=int, default=15)
    c.add_argument("--days", type=int, default=14); c.add_argument("--seed", type=int, default=0)
    c.add_argument("--tightness", type=float, default=0.85)
    c = sub.add_parser("build", help="make a roster")
    c.add_argument("hospital"); c.add_argument("--seconds", type=float, default=5)
    c.add_argument("--save")
    c = sub.add_parser("check", help="check a saved roster against every rule")
    c.add_argument("hospital"); c.add_argument("roster")
    c = sub.add_parser("repair", help="a nurse is sick: change as little as possible")
    c.add_argument("hospital"); c.add_argument("roster")
    c.add_argument("--nurse", type=int, required=True)
    c.add_argument("--days", type=int, nargs="+", required=True)
    c = sub.add_parser("explain", help="why is there no roster?")
    c.add_argument("hospital")
    c = sub.add_parser("web", help="open the planner in a browser")
    c.add_argument("--port", type=int, default=8080)
    a = p.parse_args()

    if a.cmd == "web":
        from .web import serve
        return serve(a.port)
    if a.cmd == "random":
        inst = random_instance(a.nurses, a.days, a.seed, a.tightness)
        with open(a.out, "w") as f:
            json.dump(inst.to_json(), f)
        return print("saved", a.out)
    inst = load(a.hospital)
    if a.cmd == "build":
        from .search import build
        roster = build(inst, a.seconds)
        if roster is None:
            sys.exit("No roster found. Run 'explain' to see whether one can exist.")
        show(inst, roster)
        print("unfairness score:", soft_cost(inst, roster), "(lower is better)")
        if a.save:
            with open(a.save, "w") as f:
                json.dump(roster, f)
    elif a.cmd == "check":
        bad = problems(inst, json.load(open(a.roster)))
        print("\n".join(bad) or "Every rule is satisfied.")
        sys.exit(bool(bad))
    elif a.cmd == "repair":
        from .repair import repair
        got = repair(inst, json.load(open(a.roster)), a.nurse, a.days)
        if got["roster"] is None:
            sys.exit("No repair found in the time limit.")
        sick = [(a.nurse, d) for d in a.days]
        show(inst, got["roster"], {(n, d) for n, d, _, _ in got["changes"]} | set(sick))
        for n, d, x, y in got["changes"]:
            print(f"  nurse {n}, day {d}: {x} -> {y}")
        print(len(got["changes"]), "shifts changed",
              "(the smallest possible)" if got["smallest"] else "(may not be the smallest)")
    elif a.cmd == "explain":
        from .explain import explain
        got = explain(inst)
        if got["possible"]:
            return print("A roster is possible.")
        if got["possible"] is None:
            return print("Could not decide in the time limit.")
        print("No roster is possible. These cannot all be true together:")
        print("\n".join("  - " + r for r in got["reasons"]))
        print("Any one of these would solve it:")
        print("\n".join("  - " + r for r in got["fixes"]))


if __name__ == "__main__":
    main()
