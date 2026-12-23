# Reading the dispatch code in six-item batches

[One, two or six at a time on 108 new receipts](transfer/)

[中文](README.zh-CN.md) · [Checklist comparison](checklist/) · [Four votes](checklist/FOUR.md) · [Usage](checklist/USAGE.md) · [Counts](summary.json) · [By edit](by-edit.csv) · [Derived observations](observations.json)

The first pass produced **70 correct decisions in 90 scorable positions** out of 96 planned. Errors clustered sharply. Two valid blocks missed all six decisions, and a third missed five. Those three blocks account for 17 of 20 misses. A missed position alone cannot tell us whether the model misunderstood a rule or lost alignment in a batch.

This is an API exercise with glm-5.3-flash reading supplied Python code. The separate [first-use trial](../) followed one agent through 14 cases. This exercise supplies the policy functions directly and measures prediction of their binary output. It does not test installation, discovery, tool use or the ability to perform the original task. The studies have different units and their scores should stay separate.

Both orders have an HTTP 200 result for each block.

| Metric | First | Reversed |
| --- | ---: | ---: |
| Hits among valid positions | 70/90 (77.8%) | 90/96 (93.8%) |
| Hits among all scheduled positions | 70/96 (72.9%) | 90/96 (93.8%) |
| False deliver given expected hold | 12/45 (26.7%) | 4/48 (8.3%) |
| False hold given expected deliver | 8/45 (17.8%) | 2/48 (4.2%) |
| Both correct among complete pairs | 26/42 (61.9%) | 42/48 (87.5%) |
| Complete pairs | 42/48 (87.5%) | 48/48 (100.0%) |
| All six correct among valid blocks | 9/15 (60.0%) | 12/16 (75.0%) |
| Valid blocks | 15/16 (93.8%) | 16/16 (100.0%) |
| Invalid / failed / unattempted blocks | 1 / 0 / 0 | 0 / 0 / 0 |
| Recorded attempts / retries | 16 / 0 | 28 / 12 |
| Failed attempts / HTTP 429 / status 0 | 0 / 0 / 0 | 12 / 9 / 3 |
| Blocks reaching HTTP 200 after failure | 0 | 6 |

**Reversal.** Compare the same fixture only when both orders are valid. Agreement was 66/90 (73.3%). Both decisions were right on 65 items and wrong on 1. Only the first was right on 5, only the reversal on 19. Reversing each block repeats the same 96 items. A single rerun cannot separate position effects from sampling or service variation.

**One missed tool failure.** In block 3, item 939faf3dd1 has toolStatus set to failed. Both orders predicted delivery. Reviewing all 24 disagreements and the six unavailable positions would still miss it. The [policy comparison](POLICY.md) reconstructs 10 ways to use these predictions on the same 96 fixtures.

Within the 90 positions valid in both orders, the first pass hit 70 and the second 84. The six additional valid positions in the reversed pass were all correct. Three blocks account for 16 of the 24 disagreements. The requests were sent on 23 December 2026 through the Zhipu Coding Plan API, with glm-5.3-flash, a 3,584-token cap and no temperature override. The second pass encountered nine HTTP 429 responses and three attempts without a recorded HTTP status. The comparison mixes order, time and service conditions.

[Paired audit](PAIRED.md) · Rechecking just the blocks with a known first-pass miss would expose 19 gains and hide all five losses. The full comparison includes blocks that were initially perfect.

## What was measured

[Fixture generation](fixtures.py) creates 48 controls and one single-field change per control across 16 edit types. Each edit has three pairs. A control should deliver its proposed label (D). A changed case should return HOLD (H), including a voluntary hold. The labels come from construction. The analysis separately runs [decide](../dispatch.py) and the [guard](../../blind/followup/guard.py) it imports on all 96 inputs. It checks the exact return and distinguishes JSON booleans from integer fields. Each edit row includes both the changed cases and their controls. False deliveries refer to changes and false holds to controls. Three pairs per edit permit inspection of examples, with little basis for ranking failure modes.

A seeded shuffle separates the two members of each pair into different blocks. Each of 16 blocks holds six distinct pairs' members. The first scheduled orientation alternates by block. Even call indices denote the first pass and odd indices its exact within-block reversal. These are schedule labels, independent of request timing. Each prompt supplies the guard and dispatch functions and six JSON objects without labels or pair IDs. The requested output is one uppercase D or H per input. The runner strips surrounding whitespace and requires six such letters. Call 24 had five characters before stripping. Its text was discarded and all six positions remain unscored. No alignment repair, partial credit or imputation is applied.

The valid denominator excludes entire invalid or unavailable blocks. The planned denominator always uses 96, counting only observed hits in the numerator. A pair counts as complete only if both decisions are scorable within the same pass. Directional error rates use valid positions of the corresponding expected class. A dash means there is no denominator. Status 0 means the runner recorded no HTTP status. Repeated failed requests and recoveries are counted as attempts on the original block. HTTP 200 alone does not establish valid formatting.

## Recheck offline

Use Python 3.10+ at the repository root with the source files matching revision d2debf15ad60873eb4072263e338ab9907844826. The script uses the standard library.

~~~sh
python -I -B -S first-use/model-check/analyze.py --check
~~~

The checker reconstructs the schedule and verifies a SHA-256 for each planned compact JSON tuple of system prompt, user prompt, requested model and token cap. It recomputes summary.json and by-edit.csv from the saved observations. In each call, misses lists one-based error positions in prompt order. An empty list records an exact block. An invalid_chars value records an unscorable reply. With neither field there is no HTTP 200 observation. Failures are status codes in recorded attempt order. In the summary, blocks_by_error_count lists valid block counts from zero to six misses.

The release contains derived miss positions and binary decisions reconstructed from those positions in the policy tables. It excludes response bodies, reasoning and credentials. Offline checks establish consistency with these derived records. They cannot authenticate the service response or rerun the model.
