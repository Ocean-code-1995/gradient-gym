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
  const points = lossSeries(run.events);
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
          {measured ? (
            <Loss points={points} theme={theme} />
          ) : (
            <p>Waiting for measured training points</p>
          )}
        </section>
      )}
    </>
  );
}
