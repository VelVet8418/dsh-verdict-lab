# Paired SDK protocol · 22 December 2026

This diagnostic tests an experimental small-frame encoder. It has no standing in upstream CI. The two machines are independent experiments. Do not pool results, interpret the difference between machines as an operating system effect, or use these processes to fill a hole in the scored runs.

## Protocol fixed before the comparison

- Use Node 24.22.3 and npm DSH 0.3.0-rc.4 with the shipped sdk-minimal profile, zstd sessions, the same resolver candidate and the same process-local loader on both sides. Keep all tool execution and durable checkpoints. The treatment uses synchronous checksummed compression for at most 8,192 UTF-8 bytes. Longer payloads use the original asynchronous encoder. Encoded bytes can differ.
- Run one process at a time on each host. An excluded pilot qualifies a platform when both variants have each completed the full worker at least once, with a contiguous, decodable session containing 800 calls, 800 matching results, 200 assistant messages and 100 turn ends. If qualification fails, report attempts separately. Never replace a failed comparison process.
- Each comparison starts eight fresh pairs, alternating original encoder first on odd pairs and candidate encoder first on even pairs. Each process launches a fresh CLI and reads one 2,048-character synthetic file eight times per turn for 100 turns. No stage timers in the comparison. Initialize and request limits remain 15 seconds, the worker requests shutdown at 40 seconds and the parent bound is 60 seconds. Keep nonzero exits and stop to inspect external process errors. No extrapolation or timeout substitution.
- Primary result per machine is execution time across all 100 turns. Secondary results are total wall time including start and close, stored bytes, and completion counts. Show every pair. Only summarize changes with at least six complete pairs out of eight. Compute the median of (before − after) / before × 100. Count faster pairs, also split by first variant. A favorable median alone cannot establish a production improvement, especially with failures or a reversal by order.
- Separately run four instrumented pairs on each qualified machine. Measure each append from immediately before encoding through file close. Sum the six stage durations per process for batches ending with tool/call. These are wall intervals including scheduling, not CPU costs. Check the number of compressions and qualifying input sizes. Report complete traces separately and do not subtract them from comparison results.
- On an isolated codec workload, check mixed frame decoding and event loop responsiveness. A synchronous call can delay other requests. Keep the proposal experimental even when isolated elapsed time falls. Do not weaken durability, alter timeouts, or change the default installed runtime.

## Pilot boundary

Early diagnostic probes failed with SDK initialization and transport errors on Windows. A local timer marker was added to distinguish requested shutdown at 40 seconds from other exits. All pilot attempts are excluded. Only a comparison marked complete and accompanied by matched counts and after-close checks can receive a time.

## Encoder-only diagnostic

For 1 and 32 concurrent synthetic 8,192-byte payloads, launch six fresh process pairs alternating the first variant, with four libuv workers. Warm up five times and time 41 bursts per process. Schedule an immediate callback just before invoking the encoders and time until that callback runs. Record the median and nearest-rank p95 inside each process and compare medians of those per-process values. Decode every frame outside the interval. These bursts deliberately omit I/O and are only a scheduling stress test, with no claim about a user's interactive latency.
