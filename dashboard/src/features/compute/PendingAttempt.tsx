import { useSyncExternalStore, useEffect, useState } from "react";
import { z } from "zod";
import { api, rootID } from "../../api/client";

const storageKey = "gradient-gym:pending:" + rootID;
const event = "gg:submission";
function read() {
  return sessionStorage.getItem(storageKey);
}
function subscribe(listener: () => void) {
  window.addEventListener(event, listener);
  return () => window.removeEventListener(event, listener);
}
/** Observe the pending request for this tab and storage root. */
export function usePending() {
  return useSyncExternalStore(subscribe, read);
}
/** Record a paid request before sending it. Reject a second unresolved attempt. */
export function reserve(key: string) {
  if (read()) throw Error("Resolve the pending attempt first.");
  sessionStorage.setItem(storageKey, key);
  window.dispatchEvent(new Event(event));
}
/** Clear only the matching local marker. This does not cancel a provider job. */
export function clear(key: string) {
  if (read() !== key) return;
  sessionStorage.removeItem(storageKey);
  window.dispatchEvent(new Event(event));
}

/**
 * Look up an uncertain start by key without retrying submission. Ignore late
 * lookups when the request changes or the view unmounts.
 */
export function PendingAttempt({ open }: { open: (key: string) => void }) {
  const key = usePending();
  const [retry, refresh] = useState(0);
  const [found, mark] = useState<string>();
  useEffect(() => {
    if (!key || !/^[a-f0-9]{32}$/.test(key)) return;
    let current = true;
    void api("runs/" + key, z.object({ id: z.literal(key) }))
      .then(() => {
        if (current) mark(key);
      })
      .catch(() => {});
    return () => {
      current = false;
    };
  }, [key, retry]);
  if (!key) return null;
  return (
    <section role="status">
      <p>
        Checking paid attempt <code>{key}</code>. Do not submit again until you
        verify its status.
      </p>
      {found === key ? (
        <button
          onClick={() => {
            clear(key);
            open(key);
          }}
        >
          Open existing run
        </button>
      ) : (
        <>
          <button onClick={() => refresh((n) => n + 1)}>Check again</button>
          <button
            onClick={() => {
              if (
                window.confirm(
                  "Only clear after verifying the attempt in run history and Hugging Face Jobs. This does not cancel a job. Continue?",
                )
              )
                clear(key);
            }}
          >
            Clear after manual verification
          </button>
        </>
      )}
    </section>
  );
}
