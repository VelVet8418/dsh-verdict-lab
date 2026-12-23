# When two judgments agree

[中文说明](#两次判断一致后还要检查什么) · [Policy comparison](policy.csv) · [By block](policy-blocks.csv) · [By item](policy-items.csv) · [Coverage and concentration](policy.json)

**Check the evidence before release.** A second prediction can expose disagreement. An incorrect agreement can still release a proposal that should be held. Routing only disagreements to a reviewer cannot catch that case. A deterministic release check can veto a proposed delivery, but it cannot recover a valid item already held. If the desired task is exactly this published rule on trusted, complete inputs, run the rule directly. Escalate unverified evidence, ambiguous requirements and unsupported formats. The rule cannot establish that a source report is true.

This is a **post-hoc simulation** on the same 96 synthetic items in 16 six-item blocks. The two orders repeat each item. No human decisions, review times or live dispatches were observed. The labels were built to match the code. Agreement with those labels is a consistency check, never an estimate of production accuracy.

## What changes in the 96 decisions

| Rule for automatic delivery | False deliveries out of 48 expected holds | False holds out of 48 expected deliveries | Referred | Rule checks |
|---|---:|---:|---:|---:|
| First response, hold if unavailable | 12 | 11 | 0 | 0 |
| Require two valid delivery predictions | 1 | 13 | 0 | 0 |
| Refer conflicts and incomplete pairs | 1 | 0 | 30 | 0 |
| Check all 36 joint delivery recommendations | 0 | 13 | 0 | 36 |
| Apply the reference rule everywhere | 0 | 0 | 0 | 96 |

Of the 30 referrals, 13 should deliver and 17 should hold. The first response had eight false holds among scorable controls plus three more from the invalid block. The persistent false delivery was a tool failure in block 3, item 939faf3dd1. The exercise counts checks, with no pricing or time model.

## Reading the comparison

Each full-schedule row contains 48 expected deliveries and 48 expected holds. False delivery means D on an expected H. False hold means H on an expected D. REVIEW is a separate queue with its expected classes shown. REVIEW does not deliver anything until resolved. For delay exposure, add review_expected_D to false_hold. Do not score queued items as successes.

| Policy | Treatment |
| --- | --- |
| first / reverse | Use one order. Default to H if that order lacks a valid result. |
| both_deliver | Deliver only two valid D decisions. Hold the rest. |
| review_conflicts | Queue valid disagreements. Hold missing or invalid cases. |
| review_unresolved | Also queue every item lacking two valid decisions. Count each item once. |
| resolve_conflicts / resolve_unresolved | Hypothetically apply the published rule to the corresponding queue. Accept all remaining agreements. |
| first_gate / both_gate | Check only proposed releases from first or both_deliver. A veto can only change D to H. |
| rule_only | Recompute every decision with the published rule, as a construction check. |

The rule_checks column counts hypothetical item checks, independent of the script's verification pass. Use both_valid_only for matched comparisons with denominators in policy.json. Incomplete output triggers a fallback under the relevant policy. The full-schedule fallback counts differ from the [valid-only model analysis](README.md).

A valid block is reconstructed from the expected binary label and the one-based miss positions. In policy-items.csv, invalid means the reply failed the six-letter format, failed means recorded request failures without a completed result, and pending means no recorded attempt. A valid retry supersedes previous failures. The original reply is unavailable. The checks establish consistency with published records only.

Inspect conflicts in policy-blocks.csv alongside both_valid_blocks, blocks_with_conflicts and the top one, two and three block totals in policy.json. Only blocks valid in both orders contribute. If there are no conflicts, a concentration share is undefined. The largest blocks are selected after seeing outcomes. Shared prompts couple the six positions, and a reversal alone cannot isolate order effects from service or sampling variation.

## Offline reproduction

From the repository root with Python 3.10+ and the matching public guard, dispatch, fixtures and observations files, regenerate the four derived tables and then verify them.

~~~sh
python -I -B -S first-use/model-check/policy.py
python -I -B -S first-use/model-check/policy.py --check
~~~

## 两次判断一致后还要检查什么

**放行前仍需核对证据。** 两次都误放时，只复核分歧会漏掉它。对拟放行项执行规则可以拦截误放，但已经被扣住的合格项仍会滞留。若目标就是执行已公开的规则，输入也完整可信，可直接运行规则。证据来源不明、语义含糊或格式不支持时，应暂停并补证或转人工。规则不能证明源报告属实。

在 48 条应放、48 条应扣的计划样例中，首轮不可判默认暂缓，累计误放 12 条、误扣 11 条。要求两轮都同意后再放行，误放降为 1 条，误扣增至 13 条。只核对两轮均建议交付的 36 条，可在这组样例里拦下最后一次误放，13 条误扣仍在。另一个办法是将分歧和不可判共 30 条送审，里面 13 条应放、17 条应扣，队列外依然存在那次共同误放。详见[逐项数据](policy-items.csv)。

这是对同一批 96 项、16 个六项块的事后分析。两轮顺序不同，样本没有翻倍。自建标签本就配合程序构造，规则复算用于核对一致性。没有实测人工判断、工时、生产准确率或真实放行。

[策略表](policy.csv) 中，all_items 按应放和应扣各 48 项统计。误放是应扣却放，误扣是应放却扣。待审单列，不计成功。若关心应放项的滞留，将误扣与待审中的应放数相加。首轮、逆序和双同意策略对不可判项默认扣住。review_conflicts 只送审有效分歧，review_unresolved 还送审缺失和无效项。resolve 两行模拟对相应队列执行规则，gate 两行只查拟放行项。rule_only 是全量一致性对照。

[逐项记录](policy-items.csv) 区分格式无效、请求失败和未尝试。不可判时，回退扣留不代表模型判错。比较顺序时应看 both_valid_only 和相应类别分母。[逐块记录](policy-blocks.csv) 与[集中度汇总](policy.json) 可核对分歧最多的一至三个块占多少。分歧为零时不算占比。块内六项共享提示，不能把分歧直接归因于顺序。
