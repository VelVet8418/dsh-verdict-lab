# Which blocks account for the extra correct decisions?

The reversed prompts produced **14 more correct decisions on the same 90 items**. With any one or two matched blocks removed, the difference stays positive. Removing blocks 1, 3 and 7 together changes its sign. All three had the same scheduled starting orientation. This concentration limits what a single reversal can tell us about order.

## Match the denominator first

The 96 scheduled items yielded 70 first-pass hits and 90 reverse hits. Six of that 20-hit difference came from block 13, whose first reply was invalid and whose reverse reply was entirely correct. Its six first decisions remain unscored. On the 15 shared blocks, each order faced 45 expected holds and 45 expected deliveries. The counts reconcile in both directions.

- First had 65 shared hits plus 5 unique hits, or 70/90. Reverse had 65 plus 19, or 84/90. Agreement covers 65 shared hits and one shared error. The matched difference is 14/90, or 15.6 percentage points.
- Each control also has a single-edit counterpart in another block. On the same 42 complete control/edit pairs, both members were correct in 26 pairs first and 37 reversed. The full reverse count of 42/48 includes five successes among six additional pairs. Comparing 26 to 42 mixes correctness and coverage.

## Which subset gets a second look?

Each two-row group partitions the same 15 blocks. A and B name the two within-block orientations in the published schedule. First and reverse are schedule labels. The data do not establish request chronology.

| Matched blocks grouped by | Items | First hits | Reverse hits | Difference |
|---|---:|---:|---:|---:|
| A then B | 42 | 24 | 39 | +15 |
| B then A | 48 | 46 | 45 | −1 |
| Reverse completed after request failures | 36 | 23 | 35 | +12 |
| Reverse without recorded failures | 54 | 47 | 49 | +2 |
| At least one first-pass miss | 36 | 16 | 35 | +19 |
| Perfect first pass | 54 | 54 | 49 | −5 |

A retrospective rerun limited to blocks with known mistakes would show all 19 gains and hide all five losses. That selection needs the answer key. A perfect first block has no room to improve. Likewise, excluding recovered requests removes 12 of the 14 net gains. These overlapping breakdowns cannot isolate orientation, sampling or service effects.

## How much can one block change?

Count reverse hits minus first hits, dropping the same six items from both orders each time. Across all 15 single omissions the margin ranges from +8 to +16 on 84 items. Across all 105 two-block omissions it ranges from +3 to +18 on 78. Among the 455 three-block omissions, only dropping blocks 1, 3 and 7 produces a nonpositive margin. The remaining 72 items score 69 first and 67 reversed. Those blocks were identified after seeing the outcomes. The enumeration measures sensitivity and supplies no probability for a future run.

## A shared error can sit beside five disagreements

In block 3, both orders would deliver item `939faf3dd1` despite a failed tool. They disagree on the other five items. Reviewing the 24 conflicts and six unavailable items leaves that agreement untouched. Reviewing every item in those ten affected blocks would include it among 60 items. Adding just joint delivery proposals from those blocks to the original 30 would include it among 48. Checking all 36 joint delivery proposals alone also includes it, but leaves unresolved items outside that queue. The queues have different purposes. These counts describe retrospective coverage only. They say nothing about reviewer accuracy, time or future safety.

## Reproduce offline

With Python 3.10+ run the following from the repository root if the script is beside the published tables.

~~~sh
python -I -B -S first-use/model-check/paired_audit.py
~~~

Alternatively, pass the model-check directory as the script's only argument. The script joins published miss positions to the paired item table and checks the reversal mapping before counting. It reads only observations.json and policy-items.csv. It uses the published labels and schedule, without authenticating responses or running a model.
