# Standard MBPP · resilient local scoring

**Awaiting acceptance · approved in chat.** make check (335 tests) and make web passed. Isolated reproduction confirmed Docker OOM during task 131, attempt 2. Full recovery pending merge. Previously one stopped worker lost every score. Afterward a confirmed answer OOM receives zero and an explicit memory-limit outcome; ambiguous exits stop at the affected task with a resumable checkpoint.

1. Check Docker OOM evidence before cleanup. Keep setup errors fatal, resource limits unchanged and answers private.
2. Persist verified progress under the existing receipt lock and expiry. Explicitly permit a fresh local rescore of the previous diagnostics release only, recording both versions. Never mix scorer versions or reuse historical reference scores across this change.
3. Show failed task, reason, saved count and local recovery actions. No generation, paid fallback or changed course evaluation.

Acceptance: run make check and make web; test confirmed versus ambiguous exits, interrupted replay, changed provenance and UI controls. After merge replay the verified local receipt; expect 1,542 observations and paired diagnostics. Inspect recovery and results in both themes before accepting. No open design questions. Handbook after acceptance: MBPP SFT.
