## Finding a valid roster (28 days, busy hospital)
| Nurses | Cases with a roster | Mine found | My median time | OR-Tools median time |
|---|---|---|---|---|
| 15 | 20 | 20 | 1.0 ms | 31.1 ms |
| 30 | 20 | 20 | 3.1 ms | 58.0 ms |
| 50 | 20 | 20 | 8.4 ms | 95.5 ms |

## Repairing after a nurse is sick for 3 days
| Nurses | Cases | Smallest repair found | Median changes | My median time | OR-Tools median time |
|---|---|---|---|---|---|
| 15 | 20 | 20 | 2 | 1.0 ms | 25.1 ms |
| 30 | 20 | 20 | 2 | 1.5 ms | 48.0 ms |
| 50 | 20 | 20 | 2 | 2.4 ms | 79.1 ms |

## Fairness after 5 seconds (lower is better)
| Nurses | First valid roster | Mine | OR-Tools | Proven lower limit |
|---|---|---|---|---|
| 15 | 3100 | 2346 | 2356 | 2238 |
| 30 | 5822 | 4274 | 4322 | 4212 |
| 50 | 9104 | 7172 | 7406 | 7108 |
