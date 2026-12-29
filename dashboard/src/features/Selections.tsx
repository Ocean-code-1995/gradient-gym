import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, rootID } from "../api/client";
import { saved, type Saved } from "./useEditor";
import { z } from "zod";
export const named = saved.extend({
  label: z
    .object({
      name: z.string(),
      description: z.string(),
      archived: z.boolean(),
    })
    .nullish(),
});
export type Named = z.infer<typeof named>;
export function Selections({
  token,
  promote,
  edit,
}: {
  token: string;
  promote: (s: Saved) => void;
  edit: (s: Saved, match: boolean) => void;
}) {
  const client = useQueryClient();
  const masks = useQuery({
    queryKey: ["selections", rootID],
    queryFn: () => api("selections", named.array()),
  });
  const [show, toggle] = useState(false);
  const update = useMutation({
    mutationFn: ({
      s,
      name,
      archived,
    }: {
      s: Named;
      name: string;
      archived: boolean;
    }) =>
      api(
        "selections/" + s.id,
        named,
        { name, description: s.label?.description ?? "", archived },
        token,
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: ["selections"] }),
  });
  return (
    <section>
      <h2>Saved selections</h2>
      <label>
        <input
          type="checkbox"
          checked={show}
          onChange={(e) => toggle(e.target.checked)}
        />{" "}
        Show archived
      </label>
      {(update.error || masks.error) && (
        <p role="alert">{(update.error || masks.error)?.message}</p>
      )}
      {!masks.data?.length && (
        <p>Save a selection in Model Analysis to get started.</p>
      )}
      {masks.data
        ?.filter((s) => show || !s.label?.archived)
        .map((s) => {
          const name =
            s.label?.name ??
            String(s.policy.strategy) + " · " + s.id.slice(0, 8);
          return (
            <section key={s.id}>
              <h3>{name}</h3>
              <p>{s.label?.description}</p>
              <p>
                {s.model} · {s.revision.slice(0, 10)} ·{" "}
                {s.trainable.toLocaleString()} trainable · {s.id.slice(0, 8)}
              </p>
              <details>
                <summary>Inspect policy and tensors</summary>
                <pre>
                  {JSON.stringify(s.policy, null, 2)}
                  {"\n"}
                  {s.names.join("\n")}
                </pre>
              </details>
              {!s.label?.archived && (
                <>
                  <button onClick={() => edit(s, false)}>
                    Visualize and edit a copy
                  </button>
                  <button onClick={() => edit(s, true)}>
                    Match random control
                  </button>
                  <button
                    className="primary"
                    onClick={() => promote(saved.parse(s))}
                  >
                    Promote to training →
                  </button>
                </>
              )}
              <button
                onClick={() => {
                  const next = prompt("Selection name", name);
                  if (next)
                    update.mutate({
                      s,
                      name: next,
                      archived: !!s.label?.archived,
                    });
                }}
              >
                Rename
              </button>
              <button
                onClick={() =>
                  update.mutate({ s, name, archived: !s.label?.archived })
                }
              >
                {s.label?.archived ? "Restore" : "Archive"}
              </button>
            </section>
          );
        })}
    </section>
  );
}
