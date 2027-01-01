// @vitest-environment jsdom
import { it, expect, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { DiagnosticsSettings } from "./DiagnosticsSettings";
import { SpectrumActivity } from "./SpectrumActivity";
it("opts into both measurements only when requested", () => {
  const change = vi.fn();
  render(
    <DiagnosticsSettings
      value={{ mode: "research", measurements: [] }}
      change={change}
    />,
  );
  const toggle = screen.getByLabelText(/Include sampled parameter updates/);
  expect(toggle.matches(":checked")).toBe(false);
  fireEvent.click(toggle);
  expect(change).toHaveBeenCalledWith(
    expect.objectContaining({ updates: true }),
  );
});
it("links a candidate Full measurement without inventing correlation", () => {
  const inspect = vi.fn();
  render(
    <SpectrumActivity
      data={{
        role: 1,
        captures: 1,
        groups: {
          q: {
            eligible: 2,
            rho: null,
            points: [{ name: "q0", snr: 1, rms: 0, selected: false }],
          },
        },
      }}
      inspect={inspect}
    />,
  );
  expect(screen.getByText(/Spearman ρ unavailable/)).toBeTruthy();
  fireEvent.click(screen.getByText("q0"));
  expect(inspect).toHaveBeenCalledWith("q0");
});
