# What did the 32 calls consume?

[Per-request counters](usage.csv) · [Offline check](usage.py) · [Decision quality](README.zh-CN.md) · [Four-way comparison](FOUR.md)

In all 16 paired blocks, the checklist used fewer input tokens, fewer completion tokens and less elapsed request time. It saved **19,515 reported tokens (45.4%)** across this run. The net change in correct decisions was +2 on the 90 jointly scorable items. Two different denominators matter here. The API still consumed tokens for the malformed code-prompt response.

| Prompt | HTTP 200 | Valid blocks | Input tokens | Completion tokens | Total tokens | Sum of request times |
|---|---:|---:|---:|---:|---:|---:|
| Python code | 16 | 15 | 26,664 | 16,343 | 43,007 | 154.99 s |
| Checklist | 16 | 16 | 15,960 | 7,532 | 23,492 | 77.16 s |

The local runner issued one request at a time with the same model and maximum token setting. Each request completed without a retry. Counts are the API's usage values. Time is measured around the API helper in hundredths of a second, rounded per call. It includes client and network time. The sums exclude the deliberate gaps between requests. The file contains no response text or private account identifiers.

These figures describe one fixed schedule. Changes in prompt content, length, completion behavior, caching or service load can change both token counts and elapsed time. No billing amounts, throughput estimates or causal speedups follow. The standard-library check verifies the recorded sums and paired comparisons. It cannot authenticate service responses.

## 中文

32 次请求全部返回 HTTP 200，没有重试。代码提示有一次格式无效，仍按实际返回的用量计入。16 个配对块中，清单的输入、输出令牌和调用耗时均较少。累计令牌从 43,007 降到 23,492，少 45.4%。共同可判的 90 条只多答对 2 条，不能据此认定稳定改善。请求计时包含本地与网络耗时，未计入主动等待。这里没有核算费用或测量 GPU 性能。

~~~sh
python -I -B -S -X utf8 usage.py
~~~
