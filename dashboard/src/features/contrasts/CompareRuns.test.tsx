// @vitest-environment jsdom
import { it, expect, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { CompareRuns } from "./CompareRuns";
import { jobs } from "../../api/client";

it("reorders only the offline contrast when switching reference", async () => {
  const rows = jobs.parse(
    ["a", "b"].map((id) => ({
      id,
      created: "",
      label: id,
      method: "sft",
      tags: [],
      source: null,
      protocol: null,
      score: null,
      seconds: null,
      device: null,
      status: "succeeded",
      stage: "done",
      name: id,
      profile: "quick",
      action: "training",
      time: "",
      candidate: true,
      prepared: false,
    })),
  );
  const requests: string[][] = [];
  const mock = vi
    .spyOn(globalThis, "fetch")
    .mockImplementation(async (url, opts) => {
      expect(String(url)).toContain("/api/contrasts");
      const { ids } = JSON.parse(String(opts?.body));
      requests.push(ids);
      return Response.json({
        reference: ids[0],
        method: "paired-task-v1",
        rows: ids.map((id: string) => ({
          id,
          status: "succeeded",
          strategy: id === "b" ? "LoRA r16" : "Full",
          metrics: id === "b" ? { adapter_mb: 12 } : {},
          reason: "Course summary only",
        })),
      });
    });
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <CompareRuns rows={rows} token="session" />
    </QueryClientProvider>,
  );
  try {
    fireEvent.click(screen.getByText(/Compare runs/));
    for (const box of screen.getAllByRole("checkbox")) fireEvent.click(box);
    fireEvent.click(screen.getByText("Compare saved runs"));
    await screen.findByText(/a · a \(reference\)/);
    expect(screen.getByText(/LoRA r16/)).toBeTruthy();
    expect(screen.getByText("12")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Reference"), {
      target: { value: "b" },
    });
    await waitFor(() =>
      expect(requests).toEqual([
        ["a", "b"],
        ["b", "a"],
      ]),
    );
    await screen.findByText(/b · b \(reference\)/);
  } finally {
    mock.mockRestore();
    view.unmount();
  }
});
