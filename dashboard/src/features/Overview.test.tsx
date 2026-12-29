// @vitest-environment jsdom
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Datasets } from "./Overview";
import { groups } from "./Workspace";
import { jobs } from "../api/client";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
it("separates repeated labels by stable identity and sorts newest first", () => {
  const row = {
    created: "2026",
    label: "run",
    method: "sft",
    tags: [],
    source: null,
    protocol: null,
    score: null,
    seconds: null,
    device: null,
    id: "1",
    status: "failed",
    stage: "done",
    name: "same",
    profile: "quick",
    action: "training",
    time: "",
    candidate: false,
    prepared: false,
  };
  const rows = jobs.parse([
    { ...row, experiment_id: "a" },
    { ...row, id: "2", experiment_id: "a", created: "2027" },
    { ...row, id: "3" },
  ]);
  expect(
    groups(rows).map(([id, items]) => [id, items.map((r) => r.id)]),
  ).toEqual([
    ["a", ["2", "1"]],
    ["3", ["3"]],
  ]);
});
it("does not submit a job or expose local files for remote training", async () => {
  const request = vi.fn(async () => Response.json(["course", "example.jsonl"]));
  vi.stubGlobal("fetch", request);
  const choose = vi.fn();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Datasets cloud choose={choose} />
    </QueryClientProvider>,
  );
  fireEvent.click(await screen.findByText("Select dataset"));
  expect(choose).toHaveBeenCalledWith("course");
  expect(request).toHaveBeenCalledTimes(1);
  expect(screen.getByText(/Local only/)).toBeTruthy();
});
