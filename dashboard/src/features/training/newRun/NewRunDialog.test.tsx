// @vitest-environment jsdom
import { it, expect, vi, afterEach } from "vitest";
import {
  cleanup,
  fireEvent,
  screen,
  render,
  waitFor,
  act,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { NewRunDialog } from "./NewRunDialog";
import { config } from "./fixture";
import { jobs } from "../../../api/client";
import { validateBuilder } from "../../experiments/BuilderSummary";
vi.mock("../../experiments/BuilderSummary", () => ({
  validateBuilder: vi.fn(),
}));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});
const record = {
  recipe: config,
  profile: "quick",
  generation: 2,
  id: "a".repeat(32),
};
function setup(saving = false) {
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
  const apply = vi.fn();
  const data = jobs.parse(
    ["probe", "training"].map((action) => ({
      action,
      created: "",
      label: action,
      method: "sft",
      tags: [],
      source: null,
      protocol: null,
      score: null,
      seconds: null,
      device: null,
      id: action,
      status: "succeeded",
      stage: "done",
      name: "Study",
      profile: "quick",
      time: "",
      candidate: true,
      prepared: false,
    })),
  );
  const close = vi.fn(() => view.unmount());
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <NewRunDialog
        template={config}
        token="token"
        dirty={false}
        saving={saving}
        apply={apply}
        close={close}
        history={{ data, error: null, isPending: false, refetch: vi.fn() }}
      />
    </QueryClientProvider>,
  );
  return { apply, close, next: screen.getByText("Continue →") };
}
it("filters out probes, respects a typed override and submits only one copy request", async () => {
  const fetch = vi.fn(async () => Response.json({ ...record, generation: 0 }));
  vi.stubGlobal("fetch", fetch);
  const { apply, next } = setup();
  fireEvent.change(screen.getByLabelText("Experiment"), {
    target: { value: "Other" },
  });
  fireEvent.click(screen.getByText("Duplicate existing run"));
  expect(screen.queryByText(/· probe/)).toBeNull();
  fireEvent.change(screen.getByLabelText("Training run"), {
    target: { value: "training" },
  });
  fireEvent.click(next);
  fireEvent.click(next);
  await waitFor(() => expect(apply).toHaveBeenCalledOnce());
  expect(fetch).toHaveBeenCalledOnce();
  expect(apply.mock.calls[0]?.[0]).toMatchObject({
    recipe: { experiment: { name: "Other" } },
    item: undefined,
  });
});
it("requires consent for a group move and rejects a stale draft generation", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(Response.json([record]))
      .mockResolvedValueOnce(Response.json([{ ...record, generation: 3 }])),
  );
  const { apply, next } = setup();
  fireEvent.click(screen.getByText("Load saved draft"));
  fireEvent.change(await screen.findByLabelText("Saved draft"), {
    target: { value: record.id },
  });
  fireEvent.change(screen.getByLabelText("Experiment"), {
    target: { value: "Other" },
  });
  expect(next.matches(":disabled")).toBe(true);
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(next);
  expect(await screen.findByText(/Draft changed/)).toBeTruthy();
  expect(apply).not.toHaveBeenCalled();
});
it("blocks starts during a pending save and dismisses on native cancel", () => {
  const { next, close } = setup(true);
  fireEvent.change(screen.getByLabelText("Experiment"), {
    target: { value: "Other" },
  });
  expect(next.matches(":disabled")).toBe(true);
  fireEvent(screen.getByRole("dialog"), new Event("cancel"));
  expect(close).toHaveBeenCalledOnce();
});
it("ignores validation arriving after cancellation", async () => {
  let finish = () => {};
  const checked = vi.fn(
    () =>
      new Promise<void>((resolve) => {
        finish = resolve;
      }),
  );
  vi.mocked(validateBuilder).mockImplementationOnce(async () => {
    await checked();
    return {
      version: 2,
      models: [],
      pending: [],
      deviations: [],
      choices: [],
      issues: null,
      batch: 16,
      schedule: {
        version: 1,
        profile: "quick",
        train_groups: 16,
        validation_groups: 8,
        max_steps: 10,
        eval_steps: 2,
        attempts: 1,
      },
    };
  });
  const { apply, next } = setup();
  fireEvent.change(screen.getByLabelText("Experiment"), {
    target: { value: "Study" },
  });
  fireEvent.click(next);
  await waitFor(() => expect(validateBuilder).toHaveBeenCalledOnce());
  fireEvent.click(screen.getByText("Cancel"));
  await act(async () => finish());
  expect(apply).not.toHaveBeenCalled();
});
