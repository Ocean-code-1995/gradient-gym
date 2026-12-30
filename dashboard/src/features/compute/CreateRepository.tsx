import { useLayoutEffect, useState, useRef } from "react";
import { z } from "zod";
import { api, HttpError } from "../../api/client";

const proposal = z.object({
  version: z.literal(1),
  repo: z.string(),
  ticket: z.string(),
});
const outcome = z.object({
  version: z.literal(1),
  repo: z.string(),
  state: z.enum([
    "ready",
    "created_unverified",
    "unknown",
    "denied",
    "conflict",
  ]),
});
const messages = {
  created_unverified:
    "Created, but access is unverified. Check coordinator read and writer permissions. Do not recreate.",
  unknown:
    "Creation outcome unknown. Inspect this exact repository before retrying.",
  denied: "Creation denied. Check writer permissions or create manually.",
  conflict:
    "Name in use. Choose another name or verify the existing repository separately.",
};

/** Review and confirm one private model destination independently of compute. */
export function CreateRepository({
  account,
  slug,
  token,
  select,
}: {
  account: string;
  slug: string;
  token: string;
  select: (repo: string) => void;
}) {
  const repo = account + "/" + slug;
  const [review, setReview] = useState<z.infer<typeof proposal>>();
  const [busy, setBusy] = useState(false);
  const [recovery, setRecovery] = useState(false);
  const [message, setMessage] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);
  const active = useRef(false);
  const sending = useRef(false);
  useLayoutEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
    };
  }, []);
  useLayoutEffect(() => {
    if (review) {
      dialog.current?.showModal();
      cancel.current?.focus();
    }
  }, [review]);
  async function inspect() {
    setBusy(true);
    setMessage("");
    try {
      const data = await api(
        "jobs/repositories/review",
        proposal,
        { account, slug },
        token,
      );
      if (data.repo !== repo) throw Error();
      if (active.current) setReview(data);
    } catch {
      setMessage(
        "Cannot review. Check the model name, account and both credentials.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function create() {
    if (!review || sending.current) return;
    sending.current = true;
    setBusy(true);
    dialog.current?.close();
    setReview(undefined);
    let state: z.infer<typeof outcome>["state"] = "unknown";
    try {
      const result = await api(
        "jobs/repositories/create",
        outcome,
        { repo, ticket: review.ticket },
        token,
      );
      if (result.repo === repo) state = result.state;
    } catch (error) {
      if (error instanceof HttpError && error.status === 400) {
        setMessage(
          "Review expired, changed or already used. Check the destination before reviewing again.",
        );
        return;
      }
      /* A lost response cannot establish whether creation succeeded. */
    } finally {
      setBusy(false);
      sending.current = false;
    }
    if (!active.current) return;
    if (state === "ready") {
      select(repo);
      return;
    }
    setMessage(messages[state]);
    setRecovery(state === "unknown" || state === "created_unverified");
  }
  async function verify() {
    setBusy(true);
    try {
      const result = await api(
        "jobs/destinations",
        z.object({
          account: z.literal(account),
          repo: z.literal(repo),
          revision: z.string().min(1),
        }),
        { repo },
        token,
      );
      if (active.current) select(result.repo);
    } catch {
      setMessage(
        "Not verified. Check privacy, contents and both permissions on the Hub.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <p>
        {account ? repo : "Refresh GPUs to identify your account"} · Private
        only · {recovery ? "Not verified" : "Availability not confirmed"}
      </p>
      {recovery ? (
        <>
          <a
            target="_blank"
            rel="noreferrer"
            href={"https://huggingface.co/" + repo}
          >
            Open on Hub ↗
          </a>{" "}
          <button disabled={busy} onClick={() => void verify()}>
            Check access
          </button>
        </>
      ) : (
        <button
          disabled={busy || !account || !slug}
          onClick={() => void inspect()}
        >
          Review creation
        </button>
      )}
      <p role="status">{busy ? "Waiting for the Hub…" : message}</p>
      <dialog
        ref={dialog}
        aria-labelledby="creation-title"
        onCancel={() => setReview(undefined)}
      >
        <h3 id="creation-title">Create private model repository?</h3>
        <strong>{review?.repo}</strong>
        <p>
          This creates an empty private repository on the Hub. No job will
          start. This review expires in two minutes.
        </p>
        <p>
          Future training workers receive the writer token, including permission
          to manage other repositories it created. For narrower access, create
          manually and grant access only to that repository.
        </p>
        <button
          ref={cancel}
          onClick={() => {
            dialog.current?.close();
            setReview(undefined);
          }}
        >
          Cancel
        </button>{" "}
        <button
          className="primary"
          disabled={busy}
          onClick={() => void create()}
        >
          Create private repository
        </button>
      </dialog>
    </>
  );
}
