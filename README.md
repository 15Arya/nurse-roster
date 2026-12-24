# Nurse roster planner

Builds monthly nurse rosters, repairs them when someone calls in sick, and explains why a roster is impossible.

## What it does

- **Builds** a roster that satisfies every rule, then makes it fairer (nights, weekends, personal wishes).
- **Repairs** a roster after a sick call with the fewest changes to everyone else.
- **Explains** an impossible roster: a small set of clashing rules, and changes that would fix it.
- **Web page** to view a roster, mark a nurse as sick and see what changed.

## Run it

```
python -m roster web                      # then open the address it prints
python -m roster --help                   # random, build, check, repair, explain
python -m unittest discover -s tests
```

Building and repairing need only Python 3.9+. Explaining and the benchmark also need `pip install -r requirements.txt`.

## How it works

- **Building** uses simulated annealing: start with a rough roster, make small swaps, and accept some bad swaps early on to avoid getting stuck.
- **Repairing** first looks for a repair with the fewest changes that could possibly work, then allows one more, and so on. The first one found is the smallest. If time runs out it falls back to annealing, and says the result may not be the smallest.
- **Explaining** gives every rule an on/off switch in Google OR-Tools and removes rules until only a clashing set is left.
- A separately written checker tests every finished roster against the rules.

## Results

OR-Tools is a strong general-purpose solver, used here as the reference. Its times include building its model.

### Finding a valid roster (28 days, busy hospital)
| Nurses | Cases with a roster | Mine found | My median time | OR-Tools median time |
|---|---|---|---|---|
| 15 | 20 | 20 | 1.0 ms | 31.1 ms |
| 30 | 20 | 20 | 3.1 ms | 58.0 ms |
| 50 | 20 | 20 | 8.4 ms | 95.5 ms |

### Repairing after a nurse is sick for 3 days
| Nurses | Cases | Smallest repair found | Median changes | My median time | OR-Tools median time |
|---|---|---|---|---|---|
| 15 | 20 | 20 | 2 | 1.0 ms | 25.1 ms |
| 30 | 20 | 20 | 2 | 1.5 ms | 48.0 ms |
| 50 | 20 | 20 | 2 | 2.4 ms | 79.1 ms |

### Fairness after 5 seconds (lower is better)
| Nurses | First valid roster | Mine | OR-Tools | Proven lower limit |
|---|---|---|---|---|
| 15 | 3100 | 2346 | 2356 | 2238 |
| 30 | 5822 | 4274 | 4322 | 4212 |
| 50 | 9104 | 7172 | 7406 | 7108 |

## Limits

The hospitals are randomly generated, not real data. My search cannot prove that a roster is impossible; OR-Tools does that part.
