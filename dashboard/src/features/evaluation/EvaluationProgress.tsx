import { endpoint, type Run } from "../../api/client";
import { InfoHint } from "../../ui/InfoHint";
type Events = Run["events"];
type Remote = NonNullable<Run["remote"]>;

/** Prefer the official difference; separate arm scores have already been rounded. */
export function courseGain(
  scores: { base: number; sft: number },
  comparison: string,
) {
  const match =
    /^\[compare\] \/models\/sft - \/models\/base: ([+-]?\d+(?:\.\d+)?)(?: |$)/.exec(
      comparison,
    );
  const delta = scores.sft - scores.base;
  const reported = Number(match?.[1]);
  return Math.abs(reported - delta) <= 0.00016 ? reported : delta;
}

export function EvaluationProgress({
  events,
  status,
  remote,
  id,
}: {
  events: Events;
  status: string;
  remote: Remote;
  id: string;
}) {
  const { scores, comparison } = remote;
  const final = status === "succeeded" && scores && comparison;
  if (final && scores && comparison)
    return (
      <section>
        <h2>
          Course results · 257 tasks <InfoHint topic="progress" />
        </h2>
        <div className="metrics">
          <div>
            Base<strong>{(scores.base * 100).toFixed(2)}%</strong>
          </div>
          <div>
            SFT candidate<strong>{(scores.sft * 100).toFixed(2)}%</strong>
          </div>
          <div>
            Gain
            <strong>
              {(courseGain(scores, comparison) * 100).toFixed(2)} pp
            </strong>
          </div>
        </div>
        <p>
          <code>{comparison}</code>
        </p>
        <a href={endpoint("runs/" + id + "/report")}>Export course report</a>
      </section>
    );
  const rows = events.filter((e) => e.stage === "course_progress");
  const stopped = !["running", "queued"].includes(status);
  const latest = rows.at(-1);
  const phase = stopped
    ? "Stopped · " + status
    : remote.released || (latest?.arm === "sft" && latest.kind === "arm_result")
      ? "Finalizing"
      : latest?.arm === "sft"
        ? "Evaluating SFT candidate"
        : latest
          ? "Evaluating base"
          : "Waiting for progress";
  return (
    <section>
      <header>
        <h2>
          Evaluation progress <InfoHint topic="progress" />
        </h2>
        <b role="status">{phase}</b>
      </header>
      {(["base", "sft"] as const).map((arm) => {
        const row = rows.filter((r) => r.arm === arm).at(-1);
        const name = arm === "base" ? "Base model" : "SFT candidate";
        return (
          <div key={arm}>
            <h3>{name}</h3>
            {row?.done != null && row.total === 771 ? (
              <>
                <progress
                  style={{ width: "100%", accentColor: "var(--mint)" }}
                  aria-label={name}
                  value={row.done}
                  max={771}
                />
                <header>
                  <span>
                    {row.done}/771 generations ·{" "}
                    {((100 * row.done) / 771).toFixed(1)}%
                  </span>
                  {row.running_mean != null && (
                    <span>
                      Running mean {(row.running_mean * 100).toFixed(2)}% ·
                      partial
                    </span>
                  )}
                </header>
              </>
            ) : (
              <p>
                {stopped || remote.released
                  ? "No observations"
                  : arm === "sft" &&
                      latest?.arm === "base" &&
                      latest.kind !== "arm_result"
                    ? "Waiting for base model"
                    : "Waiting for progress"}
              </p>
            )}
          </div>
        );
      })}
      {latest?.time && (
        <p>Last observation · {new Date(latest.time).toLocaleString()}</p>
      )}
      <p>
        {stopped
          ? "No verified comparison."
          : "Preliminary · final comparison available after verification."}
      </p>
    </section>
  );
}
