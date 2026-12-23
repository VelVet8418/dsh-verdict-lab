# Same receipts, two ways to explain the rule

[The 12 incomplete receipts](MISSING.md) · [One vs six receipts per call](../batch/)

[中文结果与限制](README.zh-CN.md) · [Derived observations](observations.json) · [Item comparison](items.csv) · [Block comparison](blocks.csv) · [Summary](summary.json)

Can a shorter evidence checklist reduce false deliveries without increasing false holds? The [earlier order comparison](../) had one failed tool record that both orders released. Rechecking only that known failure could miss new errors. This follow-up schedules **all 96 original synthetic receipts** under each prompt, including all 65 that both earlier orders got right. There are no new independent tasks.

**One tool failure was released four times.** In this comparison, the code prompt got 68 of 90 jointly valid items right. The checklist got 70. It corrected 13 decisions and broke 11. Dropping a single block puts the net change anywhere from −1 to +6. [Four judgments per receipt](FOUR.md) and [API usage](USAGE.md) give the error and resource trade-offs.

## What changed

C uses the original Python code prompt. K substitutes an explicit English checklist that starts with tool and process completion. The input order within each pair of calls is identical. The same system instruction, requested glm-5.3-flash model and 3,584-token limit apply to both. There are 16 blocks of six rows. Each block contains six different fixture pairs. The clean record and single-field variant belonging to a pair are in different blocks. The [design](design.py) uses the earlier first order, including its alternating block directions. Each C prompt matches its earlier digest. The two arms differ in wording, length and presentation, so they do not isolate any one of these changes.

The planned order repeats CK, KC, KC, CK four times. Each arm is scheduled first in eight blocks, four per original direction. The order was fixed in advance. Each scheduled first-arm group contains 24 intended deliveries and 24 intended holds. All three tool failures happen to fall in blocks scheduled K first (3, 11 and 14). An order effect within this small subset cannot be separated. Completion order can differ if requests are retried. The 32 SHA-256 prompt digests concatenated in schedule order as lowercase ASCII hex have SHA-256 **469461dbd58848305d3abf075212f2e0bb14b24ddcc71e44e02306827d4ea020**. The digest fixes the reconstructed prompts. It cannot independently attest to the timing or content of API calls.

The six JSON rows at the end of each prompt contain the proposed label and evidence, with no expected decisions, fixture IDs or pair numbers. The answer must be exactly six D/H characters after trimming. D means deliver the proposal. H means hold. A malformed answer invalidates the block. Do not shift, repair or assign partial credit. The observations record failed attempts in order. Zero means no HTTP status was recorded. A successful request has either a sorted list of incorrect positions starting at 1, or an invalid response length. An absent result with no failures is unattempted. No response text, credentials or private task logs are required for verification.

## Reading the results

- Compare the two prompts on **the same valid rows**. In summary.json, paired.hold covers the 48 planned H rows. Its delta is C false deliveries minus K false deliveries among matched items. A positive value indicates fewer false deliveries with K. paired.deliver applies the same convention to false holds among planned D rows.
- In every comparison except earlier_vs_current_code, a means C and b means K. In earlier_vs_current_code, a is the named earlier run and b is the new code prompt. The earlier first run has identical prompts. Its repeated results help assess variation.
- possible_delta_min and possible_delta_max are worst- and best-case changes in correct **counts** on the full scheduled subset. Retain known outcomes and let each missing prediction be correct or incorrect. These bounds describe missing data, without statistical confidence claims.
- observed uses each arm's own valid denominator. common uses the rows with both predictions present. A complete pair needs both the clean and changed row. The optional leave-one-block range removes a different shared block each time. Blocks without a given class do not enter that class's range.
- In items.csv, each of the three unfinished_tool pairs includes a normal control and a failed tool call. The known failed call 939faf3dd1 at block 3, position 4, was selected after seeing the earlier results. Treat its outcome as a diagnostic. See the other failed calls and their paired clean controls before drawing conclusions.

These are repeated predictions of [a deterministic dispatch rule](../../dispatch.py) with [a corresponding evidence check](../../../blind/followup/guard.py). The rule also underlies the synthetic labels. No live tool behavior, independent business judgment, production failure rate or model leaderboard is measured.

## Verify offline

Run inside this directory in the full repository with Python 3.10+ and assertions enabled.

~~~sh
python -I -B -S -X utf8 design.py
python -I -B -S -X utf8 analysis.py --check
python -I -B -S -X utf8 selftest.py
~~~

The [analysis](analysis.py) checks the five earlier source and observation files against LF-normalized SHA-256 values, runs the real dispatch code, checks the two prompt schedules, reconstructs decisions from binary labels and incorrect positions, then compares the four derived files. It uses the standard library. Omit --check to regenerate these files. The [self-test](selftest.py) exercises fully correct, fully wrong, invalid, failed and missing observations, malformed records and missingness bounds in memory. It never writes synthetic results.
