# When four votes still miss a failed tool · 四票都放过了同一条失败记录

[Items / 逐条](items.csv) · [Prompt comparison / 提示对照](README.zh-CN.md) · [Offline audit / 复算](four.py)

**All four predictions released 939faf3dd1 even though toolStatus was failed.** It was the only unanimous error. On the 84 shared receipts, all four voted deliver on 28, all four voted hold on 15 and 41 split. The original first prompt and its exact repeat C disagreed on 20 of 84. Nine changed from wrong to right and eleven from right to wrong. These repeated calls use one model and shared inputs.

**939faf3dd1 明确记载工具失败，四次都建议放行。** 四次均有效的 84 条中，一致放行 28 条，一致扣留 15 条，意见分歧 41 条。只有这一条四次都错。上轮首轮与本轮 C 的提示相同，仍有 20 条判断不同，其中 9 条改善、11 条退步。四次均使用同一模型，不能视作四名独立评审。

| Run / 轮次 | Hits per valid / 各自命中 | Hits on shared rows / 共同命中 |
|---|---:|---:|
| Original / 上轮首轮 | 70/90 | 64/84 |
| Reversed / 上轮反序 | 90/96 | 80/84 |
| C / 原代码复测 | 68/90 | 62/84 |
| K / 显式清单 | 76/96 | 64/84 |

Each cell below gives **false deliveries out of 41 / false holds out of 43**. Release if at least the stated number voted D, otherwise hold. The last column requires an additional check on the original receipt and, for guard, the original proposal. Both checks gave the same counts after voting.

下表每格依次列出**误放数（应扣 41 条）和误扣数（应放 43 条）**。达到门槛才放行，未达则扣留。末列另要求通过原始回执的 veto 检查，或通过还核验提议的 guard 检查，两者分别与投票组合后数字相同。

| Minimum D votes / 至少几票放行 | Votes alone / 仅投票 | With veto or guard / 追加检查 |
|---:|---:|---:|
| 1 | 26 / 0 | 2 / 0 |
| 2 | 12 / 1 | 1 / 1 |
| 3 | 4 / 6 | 0 / 6 |
| 4 | 1 / 16 | 0 / 16 |

On their own, [veto and guard](../../../blind/followup/guard.py) missed 7 and 2 of the 41 holds. The two guard misses had well-formed but conflicting labels. Across all 96 receipts the counts were 9 and 3. Neither rejected any expected delivery. [Full dispatch](../../dispatch.py) checks report agreement too and reproduced all labels by construction. These are retrospective checks of a shared synthetic rule. A zero in this table carries no deployment guarantee.

单独使用 veto 和 guard，分别漏掉 41 条应扣记录中的 7 条和 2 条。guard 漏掉的两条标签格式合法，但与报告冲突。扩展到全部 96 条时，分别漏掉 9 条和 3 条，两者均未误扣。完整分发还对照报告，与同源合成标签全部一致。以上为事后复核，表中的零不能外推为线上安全保证。

Run here with Python 3.10+ / 在本目录运行。第一条复核提示与表格，第二条按固定快照独立复算投票。

~~~sh
python -I -B -S -X utf8 analysis.py --check
python -I -B -S -X utf8 four.py
~~~
