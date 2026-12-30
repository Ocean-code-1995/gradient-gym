import { useState } from "react";
import { CreateRepository } from "./CreateRepository";
import { useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { api, rootID } from "../../api/client";
const role = z.enum([
  "invalid",
  "missing",
  "unchecked",
  "verified",
  "wrong_account",
  "denied",
  "unavailable",
]);
const status = z.object({
  version: z.literal(1),
  account: z.string().nullable(),
  coordinator: role,
  writer: role,
});
const result = z.object({
  account: z.string(),
  items: z.array(
    z.object({
      repo: z.string(),
      status: z.enum(["unknown", "empty", "occupied"]),
    }),
  ),
});
/** Explicit discovery only; listing does not grant write access. */
export function Destination({
  account,
  label,
  generation,
  output,
  edit,
  token,
}: {
  account: string;
  label: string;
  generation: number;
  output: string;
  edit: (v: string) => void;
  token: string;
}) {
  const [existing, setExisting] = useState(!!output);
  const [manual, setManual] = useState<string>();
  const [verified, setVerified] = useState("");
  const suggestion = label
    .toLowerCase()
    .replace(/[^a-z0-9_.-]+/g, "-")
    .replace(/-{2,}/g, "-")
    .replace(/\.{2,}/g, ".")
    .replace(/^[^a-z0-9]+/, "")
    .slice(0, 95)
    .replace(/[-.]+$/, "");
  const slug = manual ?? suggestion;
  const credentials = useQuery({
    queryKey: ["credentials", rootID, account],
    queryFn: () => api("jobs/credentials", status, { check: true }, token),
    enabled: false,
    retry: false,
    gcTime: 0,
  });
  const identity = credentials.data;
  const list = useQuery({
    queryKey: ["destinations", rootID, account],
    queryFn: () => api("jobs/destinations", result, {}, token),
    enabled: false,
    retry: false,
    gcTime: 0,
  });
  const access = useQuery({
    queryKey: ["access", rootID, account, output],
    queryFn: () =>
      api(
        "jobs/destinations",
        z.object({
          account: z.string(),
          repo: z.string(),
          revision: z.string(),
        }),
        { repo: output },
        token,
      ),
    enabled: false,
    retry: false,
    gcTime: 0,
  });
  const items = list.data?.account === account ? list.data.items : [];
  return (
    <div className="destination">
      <strong>Private model destination</strong>
      <p>
        <button
          disabled={credentials.isFetching}
          onClick={() => void credentials.refetch()}
        >
          Check credentials
        </button>
      </p>
      <details>
        <summary>Credential setup</summary>
        <p>
          Use your Hub login or HF_TOKEN for the coordinator. Set a separate
          GG_HF_MODEL_TOKEN for the same account in the backend’s .env and
          restart after changes. Both need access to the destination. Creation
          requires additional writer permissions.
        </p>
      </details>
      <p role="status">
        {credentials.isFetching
          ? "Checking identities…"
          : credentials.error
            ? "Credential check unavailable"
            : identity
              ? "Coordinator: " +
                identity.coordinator +
                " · Writer: " +
                identity.writer +
                (identity.account && account !== identity.account
                  ? " · Refresh GPUs"
                  : " · Identity only, not write access")
              : "Identity not checked"}
      </p>
      <button
        aria-pressed={!existing}
        onClick={() => {
          if (existing) {
            edit("");
            setVerified("");
            setExisting(false);
          }
        }}
      >
        Create new private
      </button>{" "}
      <button aria-pressed={existing} onClick={() => setExisting(true)}>
        Use existing
      </button>
      {!existing ? (
        <>
          <label>
            New repository name
            <input
              maxLength={95}
              value={slug}
              onChange={(e) => setManual(e.target.value)}
            />
          </label>
          <button onClick={() => setManual(undefined)}>
            Regenerate from checkpoint
          </button>
          <CreateRepository
            key={JSON.stringify([generation, slug, account, output])}
            account={account}
            slug={slug}
            token={token}
            select={(repo) => {
              edit(repo);
              setVerified(repo);
              setExisting(true);
            }}
          />
        </>
      ) : (
        <>
          <label>
            Empty private model repository
            <input
              list="private-models"
              placeholder="username/model"
              value={output}
              onChange={(e) => edit(e.target.value)}
            />
          </label>
          <datalist id="private-models">
            {items
              .filter((m) => m.status !== "occupied")
              .map((m) => (
                <option key={m.repo} value={m.repo}>
                  {m.status} · write access unchecked
                </option>
              ))}
          </datalist>
          <button
            disabled={!account || list.isFetching}
            onClick={() => void list.refetch()}
          >
            {list.isFetching ? "Checking…" : "Refresh repositories"}
          </button>{" "}
          <button
            disabled={!account || !output || access.isFetching}
            onClick={() => void access.refetch()}
          >
            Check access
          </button>
          {verified === output && output && !access.error && (
            <p role="status">
              Verified private destination selected. Review checks again.
            </p>
          )}
          <p>
            <a
              target="_blank"
              rel="noreferrer"
              href="https://huggingface.co/new"
            >
              Create private repository ↗
            </a>
          </p>
          {list.error && (
            <p role="alert">
              Discovery unavailable. Enter owner/repo manually.
            </p>
          )}
          {list.data && !list.isFetching && !list.error && (
            <details open>
              <summary>Recent visible repositories · {items.length}</summary>
              {!items.length && (
                <p>None visible. Enter the repository manually.</p>
              )}
              {items.map((m) => (
                <p key={m.repo}>
                  <button
                    disabled={m.status === "occupied"}
                    onClick={() => edit(m.repo)}
                  >
                    {m.repo}
                  </button>{" "}
                  {m.status === "occupied"
                    ? "Already contains files"
                    : m.status + " · check write access"}
                </p>
              ))}
            </details>
          )}
          {access.error && (
            <p role="alert">
              Could not verify access. Check owner, privacy, empty contents,
              coordinator read and writer grants.
            </p>
          )}
          {!access.isFetching &&
            !access.error &&
            access.data?.repo === output &&
            access.data.account === account && (
              <p role="status">
                Private, empty and writable at last check. Review checks again.
              </p>
            )}
        </>
      )}
      {!existing && (
        <p>
          <a target="_blank" rel="noreferrer" href="https://huggingface.co/new">
            Create manually on Hub ↗
          </a>
        </p>
      )}
    </div>
  );
}
