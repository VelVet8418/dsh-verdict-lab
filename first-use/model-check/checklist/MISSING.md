# What happens to the 12 receipts missing one vote?

At a three-vote threshold, holding every incomplete receipt gives **4 false deliveries and 11 false holds** across 96 receipts. Counting the available D votes gives **4 and 7**. Adding guard reduces false deliveries to zero for both policies on these fixtures. Four eligible deliveries account for the difference in false holds.

The [four-vote analysis](FOUR.md) uses 84 complete receipts. The other 12 each lost one vote because a six-answer block was invalid. Block 8 lost C and block 13 lost the original first prediction. No votes were retried or repaired in this analysis.

| Expected outcome on the 12 | 0 observed D | 1 D | 2 D | 3 D |
|---|---:|---:|---:|---:|
| Hold | 6 | 1 | 0 | 0 |
| Deliver | 0 | 0 | 1 | 4 |

## Keep the threshold fixed

Each cell gives **false deliveries / false holds**. Columns indicate how many D votes are required. Shared uses only the 84 complete rows (41 expected holds, 43 expected deliveries). Each other row covers all 96 (48 and 48).

| Treatment | 1 D | 2 D | 3 D | 4 D |
|---|---:|---:|---:|---:|
| Shared baseline | 26 / 0 | 12 / 1 | 4 / 6 | 1 / 16 |
| Shared + guard | 2 / 0 | 1 / 1 | 0 / 6 | 0 / 16 |
| Hold incomplete | 26 / 5 | 12 / 6 | 4 / 11 | 1 / 21 |
| Hold incomplete + guard | 2 / 5 | 1 / 6 | 0 / 11 | 0 / 21 |
| Count observed D | 27 / 0 | 12 / 1 | 4 / 7 | 1 / 21 |
| Count observed D + guard | 2 / 0 | 1 / 1 | 0 / 7 | 0 / 21 |
| Assume every missing vote is D | 33 / 0 | 13 / 1 | 4 / 6 | 1 / 17 |
| Assume D + guard | 3 / 0 | 1 / 1 | 0 / 6 | 0 / 17 |

**Hold** requires all four votes to be valid before checking the threshold. **Count** checks only the observed D count. A missing vote contributes zero and the threshold stays fixed. **Max** adds one D per missing vote as a sensitivity check. Count and max bound the false deliveries from below and above for any binary completion. The bounds reverse for false holds. Holding incomplete rows can exceed this range because even three observed D votes may be discarded.

The extra [guard](../../../blind/followup/guard.py) requires the original receipt and proposal to pass. It catches the known failed tool call `939faf3dd1` even with four D votes. Among the incomplete rows it accepts one expected hold, `f6440f46a1`. The proposed USS conflicts with the report's SSS. That row has zero observed D votes, so only the one-vote max scenario releases it. [Dispatch](../../dispatch.py) also checks report agreement.

## Reproduce offline

Run from this directory in the repository with Python 3.10+ and assertions enabled. The last command checks the pinned item table, regenerates the fixtures, checks the shared baseline and prints each incomplete row and all eight table rows.

~~~sh
python -I -B -S -X utf8 analysis.py --check
python -I -B -S -X utf8 four.py
python -I -B -S -X utf8 missing.py
~~~

An AI agent identified this question during an offline review of the [first-use exercise](../../README.md). This post-hoc comparison reuses one model's archived predictions and synthetic labels based on the same dispatch rule. It adds no new model calls, human participants or independent validation of real business decisions. The zero counts have no production guarantee.
