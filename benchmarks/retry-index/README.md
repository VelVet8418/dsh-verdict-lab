# Retry history index experiment

A single change to the V4 relationship validator. The existing validator serializes
`[retryId, retry]` on every schedule and start and also keeps a set of used IDs.
The candidate keeps a dense array of scheduled attempts per ID for the lifetime of
one artifact. It leaves the provider/policy map, admission, and ordering of errors intact.

- A new chain requires an unused ID and attempt 1. Subsequent attempts must increment
  by one and keep the same ID. Only an accepted schedule can append.
- A start must refer to an existing slot. Bounds are checked before indexing.
  Earlier attempts stay addressable after later attempts, steps, and turns.
  Coordinate mismatch still takes precedence over duplicate start.
- The 20 × 500 fixture avoids 20,000 pair serializations. Singleton IDs each incur
  an array allocation, so other workload shapes may see a different tradeoff.

## Reproduce

Tested on Node 24.22.3. Use a checkout of DeepSeek Harness at
`9e7a0955611d0ce6ad198b8b750cbb90ee1d120b`, the npm `0.3.0-rc.4` runtime
including `@types/node`, and the checkout's TypeScript compiler. Run from this
directory. Both patches are applied in memory for the comparison.

```sh
export DSH_RETRY_MODULES=/absolute/path/to/runtime/node_modules
export DSH_RETRY_SOURCE=/absolute/path/to/upstream
node test.mjs
node strict.mjs
```

The test compares the original and modified npm relationship entry points and
both TypeScript lifecycle functions. It checks acceptance, error class and exact
message on 1,585 cases (58 accepted, 1,527 rejected). Cases include all sequences
of up to four actions from a six-action alphabet, interleaved policies, changing
providers, delayed starts, unusual IDs, malformed numbers, and 20 chains of
500 attempts each with starts in reverse order. These inputs isolate lifecycle
rules. Full log decoding and timing require separate runs.

For npm-only comparison, omit `DSH_RETRY_SOURCE` and run only `node test.mjs`.
The type check always requires the upstream source directory.
Node may print an experimental
warning for TypeScript transformation. `strict.mjs` type-checks the changed file
against installed declarations with strict checks and no emit. Its optional
first argument is the path to a TypeScript compiler's `bin/tsc`.

## Files and scope

- `index.patch` applies at the upstream checkout root.
- `runtime.patch` applies at the root of `@deepseek-ai/dsh-session-format-v3-to-v4`.
  For a candidate worker only, use `node --import ./register.mjs …` with
  `DSH_RETRY_MODULES` set. The hook checks the original and candidate file
  hashes and changes only the matching resolved module. Check its exported
  `hits` counter after import. Pass the preload to the actual worker.
- The scripts leave dependencies and checkout files unchanged. The type check
  writes an isolated temporary directory and removes it on completion.
- Correctness checks give no evidence of end-to-end speedup. Compare cold
  worker medians with the same fixture, runtime, and 250 ms budget.
  [Six measured pairs](../retry-pairs/) showed no consistent speedup.

Derived from DeepSeek Harness under the [upstream MIT license](../frames/LICENSE.upstream).
AI-assisted implementation and verification.
