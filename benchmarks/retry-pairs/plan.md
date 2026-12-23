# Retry index experiment, 2026-12-22

Recorded before either pilot. Linux x64, Node v24.22.3, two logical CPUs. Fixed upstream 9e7a0955611d0ce6ad198b8b750cbb90ee1d120b and npm 0.3.0-rc.4. Compare the original released module (A) against the single retry-index change (B). Both workers use the same module hook, paths and environment apart from the selector. No files in the installed package change.

Run one excluded A then B pilot, five fresh processes per side. Verify module hashes and the same synthetic input, workload, successful worker exits, snapshot counts and content on both sides before proceeding. An over-budget result is valid. Keep all attempted runs. A pilot infrastructure or equivalence failure stops the experiment for investigation. Speed does not affect inclusion.

Then run six complete pairs in order AB, BA, AB, BA, AB, BA, serially. Each letter means one filtered invocation of the original retry-heavy first-history case with five fresh workers. No other test files, automatic retries or replacement samples. The unchanged 250 ms assertion may fail. Preserve suite exit codes separately from worker exits. Retain incomplete attempts without a score or a replacement pair.

Primary comparison is the median across complete pairs of B minus A, using the five-worker upstream one-decimal median score for each side. A negative difference favors B. Also report individual pairs, direction count and the number of scores over budget per side. Treat the six pairs as descriptive observations on this environment. No fixed performance threshold, confidence claim or extrapolation to other workloads.

A SHA256 9e643199d522a4fb729fe512fe60216c49cc9066ac7829590ddf27d2264e4817
B SHA256 650b0bad1b60b881d4bbf24a2f230603a2ec4880ae70233af143f8a7be67b7f1
