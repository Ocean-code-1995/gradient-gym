# Set up Hugging Face permissions for remote training

Use two distinct **fine-grained** tokens for the **same personal account**. The coordinator manages Jobs from your machine. The model writer creates the private destination if requested and uploads weights from the training worker. Local Smoke runs need neither token.

## 1. Choose permissions

Open [Hugging Face Access Tokens](https://huggingface.co/settings/tokens). For each token, choose **Fine-grained → Custom** or edit its permissions. Under **User permissions**, use the following settings to reproduce the tested workflow:

| Section and checkbox | `gradient-gym-coordinator` | `gradient-gym-model-writer` |
| --- | --- | --- |
| Repositories → Read contents of your repos | Yes | No |
| Repositories → Create repos and read/write/manage repos created by this token | Yes¹ | Yes for dashboard creation |
| Billing → Read billing usage and payment method status | Yes | No |
| Jobs → Start and manage Jobs | Yes | No |

¹ The working coordinator had this permission enabled. It creates private staging buckets, **not** the output model repository. We haven't isolated whether this grant is essential for staging. Enabling it on the coordinator alone does not let the writer create repositories.

Leave other user and organization permissions off for this workflow. Don't select the broad **Write** preset. Coordinator read access covers all your personal repositories. If you limit that access, ensure the coordinator can read the exact private destination.

**Narrower writer option:** The training worker receives the writer token, including authority over other repositories created by that token. To restrict it to one destination, [create an empty private model repository manually](https://huggingface.co/new). Under **Repositories permissions**, select that repository and grant the writer read and write access to the selected repository instead of user-level creation rights. Choose **Use existing** in Gradient Gym. The same applies to repositories created with a different token.

## 2. Configure the backend

From the project root after installation, run:

```sh
uv run --no-sync hf auth login
cp -n .env.example .env
chmod 600 .env
```

Choose **Paste an access token** and enter the coordinator token at the hidden prompt. The copy command preserves an existing file. Edit the root `.env` privately using the [template](../../.env.example):

```dotenv
HF_TOKEN=
GG_HF_MODEL_TOKEN=
```

Leave `HF_TOKEN` blank to use the active CLI login, or set it to the coordinator token. Paste the separate writer value after `GG_HF_MODEL_TOKEN=`. Never put either value in YAML, frontend settings, screenshots or Git. Process variables override the file, even when empty. If switching from shell exports, run `unset HF_TOKEN GG_HF_MODEL_TOKEN` in the dashboard terminal first. Restart the backend after changing the file.

## 3. Verify without starting a job

Run `uv run --no-sync gradient-gym jobs credentials` or click **Check credentials** under **Hugging Face Jobs → Private model destination**. Expect both roles to show **verified** and the coordinator to match your account. This checks identity, not repository permissions.

- **Existing destination:** Select **Use existing**, enter `owner/repo` and click **Check access**. This is read-only.
- **New destination:** Select **Create new private**, review the suggested name and click **Review creation**. Cancel to stop without writing. **Create private repository** makes a persistent change on the Hub, but does not launch training.

Look for **Verified private destination selected** or **Private, empty and writable at last check**. Stop here to avoid paid compute. Training and evaluation have separate approvals.

## Troubleshooting

| Dashboard message | Next step |
| --- | --- |
| Creation denied | Check the **writer's** user-level creation permission, save it and verify the correct writer is loaded. A grant on an older repository is insufficient. |
| Created, but access is unverified | **Do not recreate.** Check coordinator read access and writer access to the exact ID, then click **Check access** again. Verify the repository is private and empty except for `.gitattributes`. |
| Creation outcome unknown | Inspect the exact ID on the Hub before retrying. If it exists, use **Check access**. |
| Missing, invalid or wrong account | Check shell overrides, the active login and the two distinct tokens. Restart after editing `.env`. |

See [Hugging Face token security](https://huggingface.co/docs/hub/en/security-tokens) for managing and revoking tokens.
