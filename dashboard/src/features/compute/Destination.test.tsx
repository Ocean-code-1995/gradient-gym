// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { it, expect, afterEach, vi } from "vitest";
import { Destination } from "./Destination";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function setup(state: string, output = "") {
  const repo = "tester/my-model";
  const edit = vi.fn();
  const request = vi.fn(async (url: string) => {
    const path = new URL(url).pathname;
    if (path.endsWith("/review"))
      return Response.json({ repo, ticket: "ticket", version: 1 });
    if (path.endsWith("/create"))
      return Response.json({ repo, state, version: 1 });
    if (path.endsWith("/destinations"))
      return Response.json({ repo, account: "tester", revision: "verified" });
    throw Error(path);
  });
  vi.stubGlobal("fetch", request);
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
  const client = new QueryClient();
  const view = (generation: number) => (
    <QueryClientProvider client={client}>
      <Destination
        label="My Model"
        generation={generation}
        account="tester"
        token="session"
        output={output}
        edit={edit}
      />
    </QueryClientProvider>
  );
  const { rerender } = render(view(1));
  return { request, edit, repo, update: () => rerender(view(2)) };
}

it("reviews the suggested name, cancels, and only selects verified creation", async () => {
  const { request, edit, repo } = setup("ready");
  expect(request).not.toHaveBeenCalled();
  expect(screen.getByDisplayValue("my-model")).toBeTruthy();
  fireEvent.click(screen.getByText("Review creation"));
  const dialog = await screen.findByRole("dialog");
  expect(document.activeElement).toBe(screen.getByText("Cancel"));
  fireEvent(dialog, new Event("cancel"));
  expect(request).toHaveBeenCalledTimes(1);
  expect(edit).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Review creation"));
  await waitFor(() => expect(request).toHaveBeenCalledTimes(2));
  await waitFor(() =>
    expect(document.activeElement).toBe(screen.getByText("Cancel")),
  );
  fireEvent.click(screen.getByText("Create private repository"));
  await waitFor(() => expect(edit).toHaveBeenCalledWith(repo));
  expect(request).toHaveBeenCalledTimes(3);
});

it.each(["unknown", "created_unverified"])(
  "recovers %s without a second write",
  async (state) => {
    const { request, edit, repo } = setup(state);
    fireEvent.click(screen.getByText("Review creation"));
    await screen.findByRole("dialog");
    fireEvent.click(screen.getByText("Create private repository"));
    const check = await screen.findByText("Check access");
    expect(edit).not.toHaveBeenCalled();
    fireEvent.click(check);
    await waitFor(() => expect(edit).toHaveBeenCalledWith(repo));
    expect(
      request.mock.calls.filter(([url]) => url.includes("/create")),
    ).toHaveLength(1);
  },
);

it("restores a destination without creating it", () => {
  const { request } = setup("ready", "tester/saved");
  expect(screen.getByDisplayValue("tester/saved")).toBeTruthy();
  expect(request).not.toHaveBeenCalled();
});

it("drops a reviewed ticket after draft changes", async () => {
  const { update, request } = setup("ready");
  fireEvent.click(screen.getByText("Review creation"));
  await screen.findByRole("dialog");
  update();
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(request).toHaveBeenCalledTimes(1);
});
