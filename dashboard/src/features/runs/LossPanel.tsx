import { GradientTrend } from "../optimization/GradientTrend";
import { useState } from "react";
import type { Run } from "../../api/client";
import { Loss } from "../../charts/Loss";
import { lossSeries } from "../../charts/lossSeries";
import { InfoHint } from "../../ui/InfoHint";
/** Show each metric’s latest measurement, which may be from a different step. */
export function LossPanel({
  run,
  active,
  theme,
}: {
  run: Run;
  active: boolean;
  theme: string;
}) {
  const [open, setOpen] = useState(false);
  const points = lossSeries(run.events);
  const baseline = points.validation.find(([s]) => s === 0)?.[1];
  const duration = run.events.find(
    (e) => e.step === 0 && e.eval_loss !== undefined,
  )?.duration_s;
  const latest = points.validation.at(-1);
  const train = points.train.at(-1)?.[1],
    valid = points.validation.at(-1)?.[1];
  const step = [...run.events]
    .reverse()
    .find((e) => e.stage === "training" && e.step !== undefined)?.step;
  const device = [...run.events].reverse().find((e) => e.device)?.device;
  const measured = train !== undefined || valid !== undefined;
  return (
    <>
      {" "}
      {(measured ||
        (active && ["run", "resume", "training"].includes(run.action))) && (
        <section>
          <header>
            <h2>
              Loss <InfoHint topic="loss" />
            </h2>
            <span>
              <b>━ Training</b>　<span className="val">◆ Validation</span>
            </span>
          </header>
          <div className="metrics">
            <div>
              Step<strong>{step ?? "—"}</strong>
            </div>
            <div>
              Train<strong>{train?.toFixed(4) ?? "—"}</strong>
            </div>
            <div>
              Validation<strong>{valid?.toFixed(4) ?? "—"}</strong>
            </div>
            <div>
              Device<strong>{device ?? "—"}</strong>
            </div>
          </div>
          <p>
            {baseline === undefined ? (
              run.recipe.data.split.validation ? (
                "Before training · Not recorded"
              ) : (
                "No validation split · baseline unavailable"
              )
            ) : (
              <>
                ◆ Before training (step 0): {baseline.toFixed(4)}{" "}
                {duration !== undefined && " · " + duration + " s"}{" "}
                {latest && latest[0] > 0 && (
                  <>
                    {" "}
                    · Latest (step {latest[0]}): {latest[1].toFixed(4)} · Change{" "}
                    {(latest[1] - baseline).toFixed(4)}
                  </>
                )}
              </>
            )}
          </p>
          {measured ? (
            <Loss points={points} theme={theme} />
          ) : (
            <p>Waiting for measured training points</p>
          )}
          <button aria-expanded={open} onClick={() => setOpen(!open)}>
            Gradients
          </button>
          {open && (
            <GradientTrend
              arms={[
                {
                  label: "Training",
                  training: run.recipe.training,
                  id: run.id,
                  active,
                  events: run.events,
                },
              ]}
            />
          )}
        </section>
      )}
    </>
  );
}
