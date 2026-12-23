# Linux launch comparison, 2026-12-22

Written locally before the pilot. Linux x64, Node v24.22.3, two logical CPUs, npm 0.3.0-rc.4, upstream 9e7a0955611d0ce6ad198b8b750cbb90ee1d120b. Compare published app-boot (A) with the resolver-only change (B) in the same isolated installation. Both use the same Node loader, CLI entry, SDK, local adapters and original compression. No instrumentation inside resolver or CLI functions. Use fresh equal-length synthetic homes and workspaces.

Primary measurement is elapsed wall time from the worker calling harness.start() until its successful return. The sdk worker then exercises four conversations. The sdk-minimal worker then executes 100 turns, 200 requests and 800 synthetic file reads. Keep the original SDK initialization limits of 30 s and 15 s respectively, and the 90 s and 60 s worker limits. Do not substitute a deadline for elapsed time. Retain worker failures, timeouts and incomplete pairs. No additional attempts.

First run an excluded pilot, sdk AB followed by sdk-minimal AB. Validate both arms' module identities, local workload and completion before measuring. A failed pilot stops the comparison for investigation. Pilot speed has no effect on the sequence.

Then run eight serial pairs per profile. For odd pair numbers, run sdk AB then sdk-minimal AB. For even numbers, run sdk-minimal BA then sdk BA. A complete pair requires both workers to complete their workloads and verify the expected loaded resolver. Report A minus B in milliseconds, positive favoring the candidate. For each profile with at least six complete pairs, report median paired difference, direction count, and separate AB and BA medians. With fewer than eight complete pairs, the comparison describes the successful subset only.

These observations cannot isolate a function's CPU cost, predict a different machine, or explain the Windows failures. Keep these diagnostics separate from benchmark suite scores.
