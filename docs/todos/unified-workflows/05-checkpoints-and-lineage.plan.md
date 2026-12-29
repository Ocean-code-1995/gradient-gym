# Checkpoint 1.2.6 · PR 05 — Checkpoint catalog, destinations and lineage

**Implementation · [PR #48](https://github.com/Ocean-code-1995/gradient-gym/pull/48) · manual acceptance pending.** [Roadmap](../README.md#checkpoint-126--unified-experiment-workflows) · [Architecture](../../architecture.md#unified-experiment-workflows) · [UI conventions](../dashboard-ui.plan.md#design-system)

Previous: [One capability-driven training builder](04-training-builder.plan.md) · Next: [Experiment grouping, duplication, differences and drafts](06-experiment-workspace.plan.md)

## Problem and outcome

Before: a successful run links to its private checkpoint, but the next training form cannot start from it. After: name the output separately from its storage address, inspect lineage and start a compatible child draft without overwriting the parent.

## Output and completed run

```text
06 Output                                       ⓘ
Checkpoint name   [qwen3-mbpp-spectrum-25-s42]
Destination       [Private Hugging Face repository ▾]
Repository        [Basti-1995/qwen3-mbpp-spectrum-25-s42]
                    Must be empty, private and writable
Local alternative [Managed run folder]          [Review output]

Training completed ✓    SFT · Spectrum 25% · Seed 42
Checkpoint Qwen3-MBPP-Spectrum-SFT · verified private revision
[Evaluate] [Continue training ▾] [Compare] [Export]
            ├ Supervised Fine-Tuning
            ├ Direct Preference Optimization · unavailable
            └ Group Relative Policy Optimization · unavailable
```

Export means metadata or an explicitly requested download, never publication. A display label may differ from a repository slug. Suggest the destination until explicitly edited, never provision it implicitly.

```mermaid
flowchart TD
  Base[Qwen3-1.7B] --> Full[Full SFT] --> A[Checkpoint A]
  Base --> Spectrum[Spectrum SFT] --> B[Checkpoint B]
  Base --> Random[Matched random SFT] --> C[Checkpoint C]
  B -. future .-> DPO[DPO] --> D[Checkpoint D]
  B -. future .-> GRPO[GRPO] --> E[Checkpoint E]
```

## Contract and scope

Separate the trained candidate from restart state and adapter-only artifacts. “Continue training” starts a **new optimization run** with the selected weights, not an optimizer resume. Record source model revision or digest, producing run ID, parent checkpoint identity and resulting digest or Hub commit. Keep the existing parent-run link for evaluation actions distinct from training ancestry. No automatic local copy, arbitrary filesystem inputs, implicit token forwarding, overwrite, repository creation, deletion or paid continuation.

Recompute Spectrum on a changed checkpoint or explicitly review transfer of matching tensor names and shapes. Transferred names are a derived selection with parent provenance, **not** scores measured on the child. Never reuse a stale fingerprint. Future [FC-06.1](../final-certificate/06.1-preference-dpo.plan.md) needs the same frozen reference and initial policy weights.

## Implementation and acceptance

- [ ] Extend the PR 02 catalog with verified local and private checkpoint references from existing readers and receipts. Include missing, partial, unauthorized and unsupported states without hiding history. Deduplicate alternate locations by verified identity.
- [ ] Add name, destination, resolved preview and per-provider eligibility. Check empty repository, visibility, permissions and expected initial commit before remote approval. Recheck before write. Local outputs remain run-scoped.
- [ ] Expose evaluation, explicit export/download and comparison through existing eligibility checks. Resolve full compatible local SFT checkpoints in the training path; enable remote sources only when the worker can prove access and pinned identity. Disable unsupported combinations with a remedy.
- [ ] Prefill child drafts with new run ID at submission, new output destination and verified ancestry. Offer full scope, fresh analysis or reviewed transfer when compatible. Reject missing tensors, changed shapes, self-reference and ancestry cycles.
- [ ] **Automated:** Run make check and make web with fake private Hub and local checkpoints. Test tampering, lost access, output collisions, parent immutability, digest changes, no optimizer inheritance and historical records without ancestry.
- [ ] **Manual:** From a synthetic completed run, inspect A/B/C lineage and open a child draft from B. Confirm exact starting weights, blank or fresh destination, no inherited approval and no job. Remove fixture weights; expect unavailable with recovery guidance.

**Open question:** Should private remote-to-remote continuation be enabled for the first release? Default to explicit verified local reuse unless least-privilege worker read access is proven.

**Evidence:** Offline `make check` and `make web` passed. Verified local full-weight continuation; download remote weights first. No chained remote execution. Unchecked items are acceptance criteria, not claims of coverage. No paid work or publication. After explicit acceptance: `docs/handbook/checkpoints-and-lineage.md`.
