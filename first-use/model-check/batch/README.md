# One receipt per call or six?

[One, two or six at a time on 108 new receipts](../transfer/)

[中文](README.zh-CN.md) · [Plan](plan.py) · [Observations](observations.json) · [Items](items.csv) · [Blocks](blocks.csv) · [Summary](summary.json)

**On the same 78 receipts, correct decisions rose from 61 to 78 when each receipt got its own call.** The single calls also got the other 18 right, for 96/96 on this fixed synthetic set. That coverage cost six times as many calls and about 2.62 times as many tokens. Three malformed batch answers account for the gap between 78 and 96.

Consider receipt `939faf3dd1`. It says the tool failed. [Four earlier predictions](../checklist/FOUR.md) all released it. In this run the six-item batch released it again and the single call held it. This failure was already known. Both approaches correctly held the other two failed-tool examples.

## Compare the same inputs

The 112 new Zhipu API calls used glm-5.3-flash, the same system instruction and a 3,584-token output limit. **B** repeated all 16 six-receipt prompts from the [earlier checklist K](../checklist/README.md), including input order. **S** sent each of the same 96 JSON inputs separately. The only change to the checklist text was replacing “6-character” with “1-character”. Expected decisions, pair numbers and evaluation IDs were withheld.

Both arms inherit every [checklist rule](../checklist/design.py). Check completion and counts, match call and result IDs, validate ordered echoes, require exact untruncated output, then check exit status and the label for the report kind. D delivers the unchanged proposal only when all checks pass and the report agrees. H holds it. After trimming, only the required number of uppercase D/H characters is valid. A malformed response invalidates the whole call without repair.

| Jointly valid observations | B · six per call | S · one per call |
|---|---:|---:|
| Correct decisions | 61/78 | 78/78 |
| False deliveries among expected holds | 11/37 | 0/37 |
| False holds among expected deliveries | 6/41 | 0/41 |
| Both clean and edited examples correct among complete pairs | 19/31 | 31/31 |

Moving from B to S corrected 17 decisions and broke none. The [schedule](plan.py) alternated groups in a repeating BS, SB, SB, BS pattern, rotating the starting single within each group. All three invalid batches were B-first. S gained 7 correct decisions on 30 shared B-first items and 10 on 48 S-first items. Omitting each of the 16 blocks in turn left a gain of 13 to 17. Omitting an invalid block leaves the shared sample unchanged.

**Repeating K also changed individual decisions.** K and B agreed on 55/78 shared items despite identical prompts. K got 62 right and B got 61, with 11 corrections and 12 regressions. K and S agreed on 76/96. K is historical and adds no calls to the 112.

## What if missing decisions default to hold?

B blocks 1, 8 and 9 returned invalid answers of lengths 5, 6 and 4. Length alone cannot establish validity. These blocks contain 11 expected holds and 7 expected deliveries. The primary comparison excludes them. The following retrospective policies cover all 96, with 48 expected holds and 48 expected deliveries.

| Policy | Correct | False deliveries | False holds |
|---|---:|---:|---:|
| B, hold invalid | 72/96 | 11 | 13 |
| B, hold invalid and require guard | 81/96 | 2 | 13 |
| S, either policy | 96/96 | 0 | 0 |

The [guard](../../../blind/followup/guard.py) checks the original receipt and proposal format. Two conflicts survive, `f6440f46a1` and `80ae68a302`. Their labels are well formed but contradict the report. [Full dispatch](../../dispatch.py) checks agreement too. A default hold is a policy decision, so the 11 correct default holds do not count as observed model hits.

## Usage across all planned calls

| Recorded usage | B | S |
|---|---:|---:|
| Valid calls / calls | 13/16 | 96/96 |
| Prompt tokens | 15,960 | 40,760 |
| Completion tokens | 7,594 | 20,888 |
| Total tokens | 23,554 | 61,648 |
| Summed request duration | 73.58 s | 253.28 s |

Totals include invalid answers. Each original duration was rounded to 0.01 seconds before conversion to integer milliseconds in `ms`. Sums exclude gaps between requests and retry time. Neither arm retried. These figures describe recorded usage and summed durations. Billing and end-to-end elapsed time were not measured here.

## Verify offline

Run in this directory with Python 3.10+ and assertions enabled.

~~~sh
python -I -B -S -X utf8 plan.py
python -I -B -S -X utf8 analyze.py --check
~~~

The [checker](analyze.py) verifies the frozen schedule and prompt digests, reconstructs binary answers from the reference labels and one-based error positions (`misses`), and compares three derived files. Invalid responses retain only their original character count before trimming (`invalid_chars`). Raw response text is omitted. These checks establish internal consistency only.

All 48 control and single-edit pairs reuse the earlier synthetic labels derived from the same dispatch rules. The model is predicting a supplied rule. This AI exercise adds no human participants, live tool runs or independent business judgments. Separating calls also changes neighboring context and output length. Service conditions and generation may vary. The perfect score applies only to this run on these examples.
