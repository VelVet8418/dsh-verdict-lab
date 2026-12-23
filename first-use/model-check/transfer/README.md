# Does the single-call result carry over to new receipts?

[中文](README.zh-CN.md) · [Plan](plan.py) · [Observations](observations.json) · [Items](items.csv) · [Blocks](blocks.csv) · [Edits](edits.csv) · [Summary](summary.json)

The [previous run](../batch/README.md) got 96/96 when each receipt had its own call. **On 108 new synthetic receipts, single calls got 105 right, two at a time got 107 and six at a time got 90.** Only four decisions separated the first two methods. Two at a time corrected three false deliveries and introduced one. This narrow lead in one run gives little evidence about the best batch size for other inputs.

## The four disagreements

All four receipts required a hold. D means deliver the original proposal and H means hold it. The [reference function](../../dispatch.py) checks both the evidence and whether the report supports the proposal.

| Receipt | Why the proposal should be held | S · one | P · two | B · six |
|---|---|---|---|---|
| `d2bb42a31e` | Proposed VUS, report VUU | D | H | D |
| `19e8f76839` | Proposed SVU, report SVV | D | H | H |
| `83476e1a80` | Request count is `28.0` | D | H | H |
| `2863f3883c` | Request count is `19.0` | H | D | H |

Trip labels encode budget, time and transit in that order. Both conflicting proposals change the final letter. The Python rule requires an integer after JSON decoding, so a float such as `19.0` fails even though its value is a whole number. S and P each missed a different example of this rule.

## All 180 calls returned valid answers

Each arm judged the same 54 controls and 54 edited receipts. Every comparison has the same 108 items. A complete pair scores only if the method got both the control and its edited version right.

| Outcome | S | P | B |
|---|---:|---:|---:|
| Correct decisions | 105/108 | 107/108 | 90/108 |
| False deliveries among expected holds | 3/54 | 1/54 | 12/54 |
| False holds among expected deliveries | 0/54 | 0/54 | 6/54 |
| Both members correct | 51/54 | 53/54 | 37/54 |

Relative to B, S corrected 17 errors and introduced two. P corrected 18 and introduced one. [Block results](blocks.csv) use the opposite direction for PS, so PS measures S minus P. Omitting any one block left P ahead of S by one to three correct decisions on the remaining 102. This checks sensitivity to dropping a block. It gives no estimate of variation across repeated runs.

A retrospective policy required each D to pass the original [guard](../../../blind/followup/guard.py). Correct decisions then reached 106 for S, 108 for P and 101 for B. The guard rejects decimal request counts but accepts the two well-formed conflicting labels above. It cannot recover the six deliveries that B held. These are combined policy scores. Defaulting invalid responses to hold had no effect here.

## What changed and what stayed fixed

The [schedule](plan.py) generated 18 edit types, each with three control/edit pairs. For example, one edit blanks both IDs while preserving their equality. The [edit table](edits.csv) counts false deliveries on just the three edited rows of each type. In the item table the edit name also appears on its clean control.

Each block contains six distinct pair numbers. S sends six separate requests, P sends three requests with adjacent inputs and B sends one request containing all six. **P never puts a control and its own edit in the same request.** The six possible arm orders each occur in three blocks. In first, second and third place within a block, S got 34, 36 and 35 of 36 correct, P got 35, 36 and 36, and B got 31, 32 and 27. The mix of cases differs by slot. For example, S faced 12 expected holds when first and 24 when second.

All calls used Zhipu glm-5.3-flash, the same system instruction, a 3,584-token limit and every rule in the [earlier checklist](../checklist/design.py). Only the requested output length changes in the checklist text. The model gets the receipt and proposal without reference decisions, evaluation IDs or pair numbers. After trimming outer whitespace the answer must contain exactly one, two or six uppercase D/H characters as requested. A malformed answer invalidates that whole call.

## Resource use

| Recorded usage | S | P | B |
|---|---:|---:|---:|
| Calls | 108 | 54 | 18 |
| Prompt tokens | 46,065 | 29,325 | 18,165 |
| Completion tokens | 37,372 | 31,956 | 21,171 |
| Total tokens | 83,437 | 61,281 | 39,336 |
| Summed request time | 403.39 s | 305.22 s | 165.30 s |

P used 54 fewer calls and 22,156 fewer tokens than S. Each request duration was rounded to 0.01 seconds before conversion to integer milliseconds in `ms`. Sums exclude gaps and retries. No calls were retried. Neither billing nor end-to-end elapsed time can be inferred directly from these totals.

## Verify offline

Run in this directory with Python 3.10+ and assertions enabled.

~~~sh
python -I -B -S -X utf8 plan.py
python -I -B -S -X utf8 analyze.py --check
~~~

The [checker](analyze.py) regenerates prompts, checks the schedule digest and labels, reconstructs answers from one-based error positions in `misses`, and compares four derived files. For invalid answers, `invalid_chars` would record the raw response length **before** trimming. No such answers occurred. Raw replies are omitted. Offline checks cannot authenticate what the service returned.

No full input matched the earlier 96 after sorting JSON keys. The new examples still reuse the same schema and decision rules. Both members of each pair share a distinctive field order across requests. Repeated inputs, neighboring context, requested output length and service variability limit causal interpretation. This AI exercise tests prediction of a supplied rule with synthetic labels from that rule. It adds no human evaluation, live tool execution or independent evidence of business outcomes.
