# First history with a narrower V4 row check, 23 December 2026

A local plan written after the Windows microbenchmark and before the Linux pilot. No independent timestamp. Reuse the retry-index experiment's filtered Linux Host runner, using the original npm rc.4 module (A) and only the two-line admission change (B). Do not combine the retry index, storage, compression or resolver changes. Pin Node v24.22.3, two Linux x64 logical CPUs, upstream 9e7a0955611d0ce6ad198b8b750cbb90ee1d120b. Use the same CLI paths and module hook on both arms. This measures reading synthetic history in a fresh worker, not the hot loop in pilot.txt.

Run one excluded AB pilot. Each letter means five fresh workers, the original 250 ms assertion, and a single filtered file invocation with automatic retries disabled. Require identical inputs, 30,123 snapshot records with matching digests, five zero worker exits, the assigned module loaded once per worker, and the correct suite exit. A valid over-budget score is eligible. Stop before measurement if either pilot fails these checks.

Run ten serial pairs, AB then BA repeated five times. No replacements or extra pairs. Keep missing attempts and do not aggregate if the ten pairs are incomplete. Primary statistic is the median of the ten B minus A differences in the upstream one-decimal five-worker scores. Show all differences, medians split by order, count favoring B, and over-budget counts per side. A negative difference means less time with B. The earlier index experiment has its own control and must not be pooled with this run.

This is descriptive evidence on one shared machine with uncontrolled load and caches. A single fixture cannot establish a general performance improvement. Even a faster median does not establish budget compliance, general input equivalence or safety for future event schemas.

A SHA256 9e643199d522a4fb729fe512fe60216c49cc9066ac7829590ddf27d2264e4817
B SHA256 80dccc5010aaf2b8ac3b1e70e3b5a328ba0d85a12892f3c60f5ebf74e3f866bb
