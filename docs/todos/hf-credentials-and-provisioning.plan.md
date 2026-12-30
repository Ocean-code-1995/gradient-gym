# Checkpoint 1.2.8 — Hugging Face credentials and private repository creation

**Implemented locally · manual acceptance pending. No live provisioning or paid jobs.** [Roadmap](README.md#checkpoint-128--credentials-and-private-repositories) · [Architecture](../architecture.md#credential-and-repository-boundaries) · [Previous checkpoint](custom-hf-training.plan.md)

## Outcome

**Verified workflow:** [Token permissions and private repository setup](../handbook/huggingface-credentials.md). The dashboard created a personal private repository after the writer received creation rights. The subsequent access check passed on retry. The first verification failure's cause was not isolated. No additional live actions were taken to document this setup.

**Before:** After promoting a Spectrum selection, the user leaves Gradient Gym to create an empty private model repository, adjusts access, returns and checks the destination. The dashboard backend reads the writer from the process environment; normal startup does not load a project file.

**After:** Save a draft offline. For a new HF training run, accept or edit a suggested name, explicitly create a private repository, then check whether the coordinator can read it and the worker can write to it. Alternatively select an existing empty repository. Creating a repository is a persistent Hub change, never consent to training.

## What to reuse from Elumena

Reference paths below are relative to the separate Elumena checkout. Use the design, not a runtime dependency on that project.

| Evidence in Elumena | Decision for Gradient Gym |
|---|---|
| `src/backend/core/config/settings.py` re-exports settings; `app.py:32` defines AppSettings using BaseSettings. `defaults.py:18` resolves the project file relative to the package. | One small `config/credentials.py` with HuggingFaceSettings. Resolve a trusted checkout root once. No compatibility facade, parent-directory search or loading from the current experiment directory. |
| `app.py:48` configures UTF-8, ignored extras, nested overrides and optional mounted secrets. | Use UTF-8 and ignore unrelated keys. Skip nested overrides, cloud secret mounts and YAML merging for two flat keys. Do not let credentials enter Recipe. |
| `app.py:91` normalizes empty SecretStr fields and checks selected prefixes. A model validator requires keys only for active providers. `voice.py` checks optional credentials at feature startup. | Normalize the empty string, reject accidental whitespace, keep local work usable. Validate prerequisites per operation. A plausible token is not evidence of access. |
| `app.py:201` caches settings and calls ensure_keys_in_environ. `provider_status.py` reports provider checks separately. | Cache only local settings per process. Explicitly inject credentials at the adapter boundary, never export file values globally. Recheck live permissions on demand, not at import or dashboard startup. |
| `tests/unit/backend/core/config/test_app_settings.py` isolates tests with `_env_file=None`, fake environments and redaction checks. The Makefile seeds missing files without replacing an existing one. | Disable developer dotenv and cached login in fixtures. Supply a tracked blank template and optional no-clobber setup instructions; never overwrite a local file. |

**Dependency decision:** Add and lock `pydantic-settings` for the shared CLI/API loader. Gradient Gym already uses Pydantic, but does not currently declare this package. Prefer one loader over combining `uv --env-file`, shell sourcing and Python loading. A Makefile-only loader would miss direct CLI/Python calls and populate the environment inherited by children. Verify the locked worker can still bootstrap without a dotenv file.

## Local configuration contract

Root `.env.example` (empty values only):

```dotenv
# Optional: leave empty to use an existing hf auth login
HF_TOKEN=
# Distinct, fine-grained model writer; never a Jobs or billing token
GG_HF_MODEL_TOKEN=
```

- Standard entry points (`make dashboard`, direct CLI and Python coordinator) use the same loader. From a source checkout use its absolute root `.env` only. For an installed package outside that checkout, use process credentials and CLI login only unless an explicit trusted file is supplied. Never infer a file from an uploaded bundle or working directory. Missing file is normal. Keep existing Git exclusions; recommend owner-only permissions.
- Precedence per key: explicit test injection → process environment → project file. An explicitly empty higher-priority key clears the lower file value. Only a missing/empty coordinator may fall back to the existing Hub login; never fall back to it for the writer. An invalid nonempty value yields a safe error, not a silent identity switch. Test SDK credential resolution, including environment overrides. Restart to pick up file changes; clear the settings cache between tests.
- Use optional SecretStr fields with explicit aliases, exclude secrets from repr and serialization, suppress raw validation inputs and return allowlisted error codes. Reject whitespace, placeholders and equal resolved coordinator/writer credentials; no rigid token-length rule. Missing or invalid credentials must not disable local work or unrelated operations. Validate the writer only when needed. Do not log raw Pydantic errors, provider responses, URLs with credentials or exception chains.
- Audit `pipeline/processes.py` (currently inherits the environment), SDK clients and launcher. Strip credential variables from unrelated subprocesses. Never use VITE-prefixed secrets, send credentials to React, serialize them in drafts/quotes/receipts, or package dotenv files. Keep `GG_UPLOAD` as the training-only Jobs secret. No coordinator token on GPU workers.

## Authorization decision

| Operation | Required evidence |
|---|---|
| Local analysis, configuration, save/restore | None. No provider calls required. |
| Refresh hardware, billing or repository list | Coordinator login; report each missing permission independently. Listing is neither a writer check nor proof of name availability. |
| Create a private model repository | Explicit confirmation, matching personal account identities, dedicated writer with creation permission. Never retry with the coordinator. |
| Select an existing repository or use a new one | Exact owner and name, private, empty except Hub metadata, coordinator read and writer write checks. Existing repositories need separate grants if not created by this writer. |
| Launch training | Fresh review and independent paid confirmation; retain all 1.2.7 checks. |

**Trade-off to verify:** The fine-grained option “Create repos and read/write/manage repos created by this token” could let one writer create and upload without repeated grants. It does not imply the coordinator can read those repositories. The current training worker receives that same writer, so this option also extends its authority to create and manage other repositories created by the token. Explain this before opt-in. Keep the existing repository-only writer path fully functional; no broad Write preset, silent permission changes or guarantee of automatic future access. If that scope is unacceptable, keep external creation and per-repository grants. A dedicated local creator is a possible follow-up, not an automatic solution to writer permissions.

References: [Hub create_repo](https://huggingface.co/docs/huggingface_hub/en/package_reference/hf_api#huggingface_hub.HfApi.create_repo) · [token scopes](https://huggingface.co/docs/hub/en/security-tokens) · [HF_TOKEN precedence](https://huggingface.co/docs/huggingface_hub/en/package_reference/environment_variables#hftoken).

## Workflow and wireframes

```mermaid
flowchart TD
    S[Local settings] --> A[Coordinator and writer adapters]
    D[Draft] --> N[Suggest editable name]
    D --> E[Choose existing or enter manually]
    N --> C{Confirm exact private destination?}
    C -->|Cancel| D
    C -->|Create once| H[Hub create_repo]
    A --> H
    H --> V[Verify owner, privacy, emptiness, read and write]
    E --> V
    A --> V
    V -->|Blocked| F[Explain and recheck without recreating]
    V -->|Ready| R[Select destination and invalidate old quote]
    R --> Q[Review training cost]
    Q --> P{Separate paid approval}
```

Illustrative UI states; not live account results. Reuse [the dashboard design system](dashboard-ui.plan.md#design-system).

```text
Hugging Face Jobs                                [Check credentials]
Coordinator     CLI login · identity unchecked
Model writer    Configured · permissions unchecked              ⓘ
No secrets displayed. Restart after editing .env.

Destination      (●) Create new private    ( ) Use existing
Owner            example-user · personal account
Repository name  [gradient-gym-qwen3-0.6b-mbpp-sft-spectrum25]
                 [Regenerate from checkpoint]     Private only
                 Availability not confirmed
[Save draft]                                  [Review creation]
```

```text
Create private model repository?
example-user/gradient-gym-qwen3-0.6b-mbpp-sft-spectrum25
Creates an empty repository on the Hub. Does not launch a job.
[Cancel]                               [Create private repository]

Created · coordinator cannot read this destination
Grant read access, then check again. Do not create a second repo.
[Open on Hub ↗] [Check access]              [Review training cost: disabled]
```

```text
Destination      ( ) Create new private    (●) Use existing
[Search or enter owner/repo…]                  [Refresh repositories]
example-user/experiment-a    Empty · access unchecked
example-user/experiment-b    Contains weights · unavailable
[Check access]   Private · empty · writable at last check
                                             [Review training cost]
```

Default to new for a fresh, unset HF draft; preserve an existing destination on restore. Derive a Hub-safe slug from the actual checkpoint suggestion or manual label. Keep overrides stable and separate from the checkpoint label. Changing inputs never renames an existing Hub resource. Reuse the single draft action. Focus Cancel initially, support Escape and focus return, announce async results, preserve edits on errors, and check keyboard, narrow layouts and both themes.

## Implementation and acceptance checklist

1. **Settings and isolation**
   - [x] Add the settings loader, dependency lock, blank template and isolated fixtures. Resolve both identities consistently in the existing HF client, Hub adapter and Jobs secret selection. Check every SDK call for accidental fallback to a different token.
   - [x] Test missing files, changed working directories, explicit overrides, empty and malformed values, distinctness including cached login, cache reset, unrelated keys and startup without credentials. Assert sentinel secrets are absent from logs, browser responses, process environments, archives and saved artifacts.
2. **Read-only readiness**
   - [x] Add a pipeline operation and session-protected API for sanitized status. Separate local presence from explicit identity checks with bounded timeouts. Distinguish missing, unchecked, verified identity, denied, wrong account and unavailable. Only destination checks may claim write access. No startup calls to the Hub.
   - [x] Keep SDK calls in `execution/providers/huggingface/hub.py`. Use existing discovery and output_revision checks. Support the CLI and React through the same operations; parse versioned responses with Zod. Do not return credential values, even masked fragments.
3. **Explicit provisioning**
   - [x] Add a dedicated review/confirm operation outside job submission. Bind short-lived single-use confirmation to session, owner, exact validated slug, writer identity and private model type. Reject stale or changed requests. Derive owner server-side, reject namespaces in the slug and exclude organizations.
   - [x] Send one explicit writer POST to the same Hub endpoint with model type and private visibility; never accept an existing repository as a successful creation. The pinned SDK 2.8.0 loops on a special concurrent-operation 409, so the adapter uses HTTPX with a 15-second timeout, no redirects or retries. Do not treat an inaccessible name as free. On collision offer another name or explicit existing-repo verification. Never reuse silently, change visibility, delete or overwrite.
   - [x] Handle double-clicks, concurrent creation, cancellation and timeout after possible success. Do not retry creation automatically. Reconcile by exact ID; retain a created-but-unverified destination on partial failure. No rollback deletion. Preserve draft edits and invalidate stale approvals.
   - [x] Verify both roles after creation. Recheck ownership, access, emptiness and revision during cost review and submission. Never make creation a side effect of promotion, draft save, cost review, training start or evaluation.
4. **Dashboard and offline verification**
   - [x] Extend the existing Destination component and jobs transport with the wireframes above. Avoid a second save action or credential editor. Ignore stale replies after account, root, destination or mode changes. Allow manual entry and the existing external creation link.
   - [x] Run `make check` and `make web`. Fake all Hub, token cache, time and Jobs operations. Verify private-only arguments, caller identity, duplicate protection, denied creation, restricted listing, occupied destinations, ambiguous results, no secret leakage and zero job submissions. Exercise confirmation, keyboard cancellation, creation recovery and draft restoration.
5. **Manual acceptance**
   - [ ] With synthetic accounts, verify local startup without credentials, explicit status checks, suggested name editing, cancellation without writes and successful selection after verification. Restore a saved destination without recreating it.
   - [x] Personal private repository creation and subsequent access verification observed in the dashboard. No further creation required.

**Open question:** Can the chosen creator-scoped writer and coordinator discover and verify a newly created repository without updating grants? Treat this as unverified until the live check. Never advertise the workflow as permission-free.

**Exclusions:** No browser token storage or editing, token issuance, automatic grant management, organization provisioning, public repositories, provisioning during training, secret vault or database.

**Offline verification:** Run `make check` and `make web`. See `tests/integration/test_provisioning.py` and `dashboard/src/features/compute/Destination.test.tsx` for simulated identity checks, one-shot approval, cancellation and recovery. The CLI equivalents are `gradient-gym jobs credentials` (live read) and `gradient-gym jobs create-repo <slug>` (requires typing CREATE and the full name). Only use the latter with explicit approval. If needed, copy `.env.example` with `cp -n .env.example .env`, set owner-only permissions, edit locally and restart. This documentation pass checked the dashboard flow against the observed results and the commands against the implementation; it did not repeat login or remote calls.
